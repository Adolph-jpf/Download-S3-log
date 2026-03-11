"""
S3文件下载器 - 优化版
===================
功能：
1. 单文件/批量下载S3日志文件
2. 支持Excel批量导入（LOTNUMBER, Month, TESTER）
3. 优化的GUI和性能
4. 改进的错误处理和进度显示
"""

import boto3
import tkinter as tk
from tkinter import filedialog, ttk, simpledialog
import tkinter.messagebox as msg
from botocore.exceptions import ClientError, EndpointConnectionError, BotoCoreError
from botocore.config import Config
from requests.exceptions import SSLError
import requests
import threading
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import os
from datetime import datetime
from typing import List, Dict, Optional, Tuple, Callable
import pandas as pd
from contact_parser_core import ContactLogParser


# 配置
BUCKET_NAME = os.getenv("DLLOG_S3_BUCKET", "sdss-testdata-transfer-prod")
ENDPOINT_URL = os.getenv("DLLOG_S3_ENDPOINT", "https://s3.csj01.wdc.com")
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_SESSION_TOKEN = os.getenv("AWS_SESSION_TOKEN", "")
MAX_WORKERS = 5  # 并发下载线程数
TESTER_MAPPING_FILE = "Tester ip address 8.xlsx"

# 全局变量
ssl_verify = False
s3 = None
download_lock = threading.Lock()


def init_s3_client():
    """根据当前SSL设置初始化S3客户端"""
    global s3
    # 配置boto3以兼容不同的S3实现
    # 禁用可能导致问题的功能
    config = Config(
        retries={'max_attempts': 3, 'mode': 'standard'},
        signature_version='s3v4',
        s3={
            'addressing_style': 'path',
            'payload_signing_enabled': False  # 禁用payload签名
        },
        # 禁用可能导致问题的HTTP头
        parameter_validation=False
    )
    client_kwargs = {
        "endpoint_url": ENDPOINT_URL,
        "verify": ssl_verify,
        "config": config,
    }
    if AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY:
        client_kwargs["aws_access_key_id"] = AWS_ACCESS_KEY_ID
        client_kwargs["aws_secret_access_key"] = AWS_SECRET_ACCESS_KEY
    if AWS_SESSION_TOKEN:
        client_kwargs["aws_session_token"] = AWS_SESSION_TOKEN

    s3 = boto3.client("s3", **client_kwargs)


def list_s3_objects(bucket_name: str, prefix: str) -> List[str]:
    """列出S3中指定前缀的所有对象"""
    file_keys = []
    continuation_token = None
    
    while True:
        try:
            if continuation_token:
                response = s3.list_objects_v2(
                    Bucket=bucket_name,
                    Prefix=prefix,
                    ContinuationToken=continuation_token
                )
            else:
                response = s3.list_objects_v2(
                    Bucket=bucket_name,
                    Prefix=prefix
                )
            
            if 'Contents' in response:
                file_keys.extend([content['Key'] for content in response['Contents']])
            
            continuation_token = response.get('NextContinuationToken')
            if not continuation_token:
                break
        except Exception as e:
            print(f"列出对象时出错: {e}")
            break
    
    return file_keys


def download_file_safe(bucket_name: str, file_key: str, local_path: str) -> Tuple[bool, str]:
    """安全下载单个文件 - 使用多种方法尝试"""
    try:
        # 确保目录存在
        os.makedirs(os.path.dirname(local_path) if os.path.dirname(local_path) else '.', exist_ok=True)
        
        # 方法1: 尝试使用boto3的download_file（最简单）
        try:
            s3.download_file(bucket_name, file_key, local_path)
            return True, f"成功: {os.path.basename(local_path)}"
        except Exception as e1:
            # 方法2: 如果失败，尝试使用get_object但不使用某些可能不支持的参数
            try:
                # 使用最简单的get_object调用
                response = s3.get_object(
                    Bucket=bucket_name,
                    Key=file_key
                )
                with open(local_path, 'wb') as f:
                    # 分块读取，避免内存问题
                    body = response['Body']
                    while True:
                        chunk = body.read(8192)
                        if not chunk:
                            break
                        f.write(chunk)
                return True, f"成功: {os.path.basename(local_path)}"
            except Exception as e2:
                # 方法3: 如果都失败，尝试使用requests直接下载（需要生成签名URL）
                try:
                    # 生成预签名URL
                    url = s3.generate_presigned_url(
                        'get_object',
                        Params={'Bucket': bucket_name, 'Key': file_key},
                        ExpiresIn=3600
                    )
                    # 使用requests下载
                    r = requests.get(url, verify=ssl_verify, stream=True)
                    r.raise_for_status()
                    with open(local_path, 'wb') as f:
                        for chunk in r.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)
                    return True, f"成功: {os.path.basename(local_path)}"
                except Exception as e3:
                    raise Exception(f"所有下载方法都失败: boto3_download={str(e1)}, get_object={str(e2)}, presigned_url={str(e3)}")
        
    except Exception as e:
        return False, f"失败: {os.path.basename(local_path)} - {str(e)}"


def download_files_by_keyword(
    bucket_name: str,
    path: str,
    keyword: str,
    directory: str,
    progress_callback: Optional[Callable[[str], None]] = None,
    exclude_qb: bool = False,
    exact_match: bool = False
) -> Dict[str, any]:
    """
    根据关键字下载文件
    
    返回: {
        'total': 总文件数,
        'downloaded': 成功下载数,
        'failed': 失败数,
        'files': 下载的文件列表
    }
    """
    result = {
        'total': 0,
        'downloaded': 0,
        'failed': 0,
        'files': []
    }
    
    try:
        # 列出所有文件
        all_files = list_s3_objects(bucket_name, path)
        
        # 过滤逻辑
        if exact_match:
            # 精确匹配：文件名必须以 keyword 开头，且紧跟的字符不能是 "." (排除衍生 Lot)
            def is_exact_match(filename, kw):
                filename_up = filename.upper()
                kw_up = kw.upper()
                if not filename_up.startswith(kw_up):
                    return False
                # 如果关键字后面还有字符，检查第一个字符是否为 "."
                if len(filename_up) > len(kw_up):
                    next_char = filename_up[len(kw_up)]
                    if next_char == ".":
                        return False
                return True

            filtered_files = [
                f for f in all_files 
                if is_exact_match(f.split('/')[-1], keyword)
            ]
        else:
            # 模糊匹配：包含关键字即可
            filtered_files = [
                f for f in all_files 
                if keyword.upper() in f.upper() and path in f
            ]

        # 如果开启了屏蔽 .QB 结尾的日志
        if exclude_qb:
            # 改进过滤逻辑：检查文件名中是否包含 .QB 标识（例如 .QB_ 或 .QB.zip）
            filtered_files = [f for f in filtered_files if ".QB" not in f.upper().split('/')[-1]]
        
        result['total'] = len(filtered_files)
        
        if not filtered_files:
            if progress_callback:
                progress_callback(f"在路径 {path} 中未找到包含关键字 '{keyword}' 的文件")
            return result
        
        # 使用线程池下载
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {}
            
            for file_key in filtered_files:
                filename = file_key.split("/")[-1]
                local_path = os.path.join(directory, filename)
                
                # 如果文件已存在，跳过
                if os.path.exists(local_path):
                    result['downloaded'] += 1
                    result['files'].append(f"已存在: {filename}")
                    if progress_callback:
                        progress_callback(f"跳过已存在文件: {filename}")
                    continue
                
                future = executor.submit(download_file_safe, bucket_name, file_key, local_path)
                futures[future] = (file_key, filename)
            
            # 处理下载结果
            for future in as_completed(futures):
                file_key, filename = futures[future]
                try:
                    success, message = future.result()
                    if success:
                        result['downloaded'] += 1
                        result['files'].append(message)
                    else:
                        result['failed'] += 1
                        result['files'].append(message)
                    
                    if progress_callback:
                        progress_callback(f"[{result['downloaded'] + result['failed']}/{result['total']}] {message}")
                except Exception as e:
                    result['failed'] += 1
                    if progress_callback:
                        progress_callback(f"下载 {filename} 时出错: {str(e)}")
    
    except Exception as e:
        if progress_callback:
            progress_callback(f"下载过程出错: {str(e)}")
        result['failed'] = result['total']
    
    return result


def _extract_mapping_from_dataframe(df: pd.DataFrame) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    if df is None or df.empty:
        return mapping
    cols = {str(c).strip().upper(): c for c in df.columns}
    if "SDSS_ID" not in cols or "HANDLER_ID" not in cols:
        return mapping
    for _, row in df.iterrows():
        sdss = row.get(cols["SDSS_ID"])
        handler = row.get(cols["HANDLER_ID"])
        if pd.isna(sdss) or pd.isna(handler):
            continue
        sdss_val = str(sdss).strip().upper()
        handler_val = str(handler).strip()
        if sdss_val:
            mapping[sdss_val] = handler_val
    return mapping


def _extract_mapping_from_raw(df_raw: pd.DataFrame) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    if df_raw is None or df_raw.empty:
        return mapping
    for idx, row in df_raw.iterrows():
        values = [str(v).strip().upper() for v in row if pd.notna(v)]
        if "SDSS_ID" in values and "HANDLER_ID" in values:
            col_map: Dict[str, int] = {}
            for col_idx, val in row.items():
                if pd.isna(val):
                    continue
                name = str(val).strip().upper()
                if name in ("SDSS_ID", "HANDLER_ID"):
                    col_map[name] = col_idx
            if "SDSS_ID" not in col_map or "HANDLER_ID" not in col_map:
                continue
            r = idx + 1
            while r < len(df_raw):
                sdss = df_raw.at[r, col_map["SDSS_ID"]]
                handler = df_raw.at[r, col_map["HANDLER_ID"]]
                if (pd.isna(sdss) or str(sdss).strip() == "") and (pd.isna(handler) or str(handler).strip() == ""):
                    break
                if pd.notna(sdss) and pd.notna(handler):
                    sdss_val = str(sdss).strip().upper()
                    handler_val = str(handler).strip()
                    if sdss_val:
                        mapping[sdss_val] = handler_val
                r += 1
    return mapping


@lru_cache(maxsize=1)
def load_tester_mapping(mapping_path_str: str) -> Dict[str, str]:
    mapping_path = Path(mapping_path_str)
    if not mapping_path.exists():
        return {}
    mapping: Dict[str, str] = {}
    try:
        sheets = pd.read_excel(mapping_path, sheet_name=None, dtype=str)
        for sheet_name, df in sheets.items():
            mapping.update(_extract_mapping_from_dataframe(df))
            if mapping:
                continue
            raw_df = pd.read_excel(mapping_path, sheet_name=sheet_name, header=None, dtype=str)
            mapping.update(_extract_mapping_from_raw(raw_df))
    except Exception:
        return mapping
    return mapping


def normalize_tester(tester: str) -> str:
    if not tester:
        return tester
    tester_clean = tester.strip()
    if not tester_clean:
        return tester_clean
    tester_upper = tester_clean.upper()
    if tester_upper.startswith("ADH") or tester_upper.startswith("SHRACK"):
        return tester_clean
    mapping_path = Path(__file__).with_name(TESTER_MAPPING_FILE)
    mapping = load_tester_mapping(str(mapping_path))
    return mapping.get(tester_upper, tester_clean)


def read_excel_batch(file_path: str) -> List[Dict[str, str]]:
    """读取Excel文件，返回批量下载任务列表"""
    try:
        df = pd.read_excel(file_path)
        
        # 标准化列名（不区分大小写）
        df.columns = df.columns.str.upper()
        
        # 检查必需的列
        required_cols = ['LOTNUMBER', 'MONTH', 'TESTER']
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            raise ValueError(f"Excel文件缺少必需的列: {', '.join(missing_cols)}")
        
        # 转换为任务列表
        tasks = []
        for _, row in df.iterrows():
            lot = str(row['LOTNUMBER']).strip()
            month = str(row['MONTH']).strip()
            tester = str(row['TESTER']).strip()
            
            # 跳过空行
            if pd.isna(lot) or pd.isna(month) or pd.isna(tester):
                continue
            
            # 格式化月份（支持多种格式，包括 2025M5, 2025M06, 2025-05, 202505 等）
            month_upper = month.upper()
            if 'M' in month_upper:
                # 处理 2025M5 或 2025M05 格式
                try:
                    parts = month_upper.split('M')
                    year_part = parts[0].strip()
                    month_part = parts[1].strip()
                    # 补足两位月份
                    if month_part.isdigit():
                        formatted_month = f"{year_part}{int(month_part):02d}"
                    else:
                        formatted_month = month.replace('M', '').replace('-', '').replace('/', '')
                except:
                    formatted_month = month.replace('M', '').replace('-', '').replace('/', '')
            elif len(month) == 6 and month.isdigit():
                # YYYYMM 格式
                formatted_month = month
            elif len(month) == 7 and '-' in month:
                # YYYY-MM 格式
                formatted_month = month.replace('-', '')
            else:
                # 尝试解析其他标准日期格式
                try:
                    dt = pd.to_datetime(month)
                    formatted_month = dt.strftime('%Y%m')
                except:
                    formatted_month = month.replace('-', '').replace('/', '').replace(' ', '')
            
            # 将 SDSS_ID 类格式映射为 Handler_ID (例如 ADTSH27 -> ADH199)
            tester_mapped = normalize_tester(tester)

            tasks.append({
                'lot': lot,
                'month': formatted_month,
                'tester': tester_mapped
            })
        
        return tasks
    except Exception as e:
        raise Exception(f"读取Excel文件失败: {str(e)}")


def build_s3_path(month: str, tester: str) -> str:
    """构建S3路径"""
    return f"TOP_Data/{month}/STDatalogs_ADH/{tester}"


def update_ssl_verify():
    """更新SSL验证设置"""
    global ssl_verify, s3
    ssl_verify = not ssl_verify_var.get()
    init_s3_client()


def check_s3_connection():
    """检测S3连接"""
    try:
        s3.list_buckets()
        return True, "S3连接正常"
    except SSLError as e:
        return False, f"SSL证书错误: {str(e)}"
    except ClientError as e:
        error_code = e.response.get('Error', {}).get('Code', '')
        if error_code in ('InvalidAccessKeyId', 'SignatureDoesNotMatch'):
            return False, f"认证失败: {str(e)}"
        return False, f"S3错误: {str(e)}"
    except (EndpointConnectionError, BotoCoreError) as e:
        return False, f"连接错误: {str(e)}"
    except Exception as e:
        return False, f"未知错误: {str(e)}"


def check_connection():
    """带证书错误提示的连接检测"""
    try:
        connection_ok, error_msg = check_s3_connection()
        
        if not connection_ok:
            if "SSL证书错误" in error_msg:
                choice = msg.askyesno(
                    "证书错误",
                    f"{error_msg}\n\n是否忽略证书验证并继续连接？",
                    icon="warning"
                )
                if choice:
                    global ssl_verify
                    ssl_verify = False
                    update_ssl_verify()
                    connection_ok, error_msg = check_s3_connection()
                    if connection_ok:
                        msg.showinfo("连接状态", "✅ 已忽略证书验证\n连接成功")
                    else:
                        msg.showerror("连接失败", f"忽略证书后仍失败:\n{error_msg}")
                else:
                    msg.showinfo("操作取消", "已保持原有证书验证设置")
            else:
                msg.showerror("连接错误", f"❌ 连接失败:\n{error_msg}")
        else:
            msg.showinfo("连接状态", "✅ S3连接正常")
    
    except Exception as e:
        msg.showerror("检测异常", f"严重错误:\n{str(e)}")


class DownloadProgressWindow:
    """下载进度窗口"""
    def __init__(self, parent, total_tasks: int):
        self.window = tk.Toplevel(parent)
        self.window.title("下载进度")
        self.window.geometry("600x400")
        
        self.total_tasks = total_tasks
        self.completed_tasks = 0
        
        # 进度条
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            self.window,
            variable=self.progress_var,
            maximum=100,
            length=500
        )
        self.progress_bar.pack(pady=10, padx=20, fill='x')
        
        # 状态标签
        self.status_label = tk.Label(
            self.window,
            text=f"准备开始... (0/{total_tasks})",
            font=("Arial", 10)
        )
        self.status_label.pack(pady=5)
        
        # 当前文件标签
        self.current_file_label = tk.Label(
            self.window,
            text="当前文件: 无",
            font=("Arial", 9),
            fg="gray"
        )
        self.current_file_label.pack(pady=2)
        
        # 日志文本框
        log_frame = tk.Frame(self.window)
        log_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        scrollbar = tk.Scrollbar(log_frame)
        scrollbar.pack(side='right', fill='y')
        
        self.log_text = tk.Text(
            log_frame,
            height=15,
            yscrollcommand=scrollbar.set,
            font=("Consolas", 9)
        )
        self.log_text.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.log_text.yview)
        
        # 关闭按钮（初始禁用）
        self.close_btn = tk.Button(
            self.window,
            text="关闭",
            command=self.window.destroy,
            state='disabled'
        )
        self.close_btn.pack(pady=10)
    
    def update_progress(self, message: str, current: int = None):
        """更新进度"""
        if current is not None:
            self.completed_tasks = current
        
        progress = (self.completed_tasks / self.total_tasks * 100) if self.total_tasks > 0 else 0
        self.progress_var.set(progress)
        self.status_label.config(text=f"进行中... ({self.completed_tasks}/{self.total_tasks})")
        
        # 更新日志
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert('end', f"[{timestamp}] {message}\n")
        self.log_text.see('end')
        self.window.update()
    
    def set_current_file(self, filename: str):
        """设置当前下载的文件"""
        self.current_file_label.config(text=f"当前文件: {filename}")
    
    def complete(self, message: str):
        """完成下载"""
        self.progress_var.set(100)
        self.status_label.config(text=f"完成! {message}")
        self.current_file_label.config(text="")
        self.close_btn.config(state='normal')
        self.log_text.insert('end', f"\n[{datetime.now().strftime('%H:%M:%S')}] ✅ {message}\n")
        self.log_text.see('end')


def _get_download_flags() -> Tuple[bool, bool]:
    """读取界面上的下载过滤配置。"""
    return exclude_qb_var.get(), exact_match_var.get()


def _run_download_job(
    keyword: str,
    s3_path: str,
    target_dir: str,
    exclude_qb: bool,
    exact_match: bool,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Dict[str, any]:
    """统一执行一次下载任务（单次/批量共用）。"""
    return download_files_by_keyword(
        BUCKET_NAME,
        s3_path,
        keyword,
        target_dir,
        progress_cb,
        exclude_qb=exclude_qb,
        exact_match=exact_match,
    )


def _build_download_summary(result: Dict[str, any]) -> str:
    return f"总计: {result['total']}, 成功: {result['downloaded']}, 失败: {result['failed']}"


def _prepare_batch_task_directory(base_directory: str, lot: str, month: str, tester: str) -> str:
    task_dir = os.path.join(base_directory, f"{lot}_{month}_{tester}")
    os.makedirs(task_dir, exist_ok=True)
    return task_dir


def handle_single_download():
    """处理单次下载"""
    keyword = keyword_entry.get("1.0", "end").strip()
    path = path_entry.get("1.0", "end").strip()
    exclude_qb, exact_match = _get_download_flags()
    
    if not keyword or not path:
        msg.showerror("错误", "请输入关键字和路径")
        return
    
    directory = filedialog.askdirectory()
    if not directory:
        return
    
    # 创建进度窗口
    progress_window = DownloadProgressWindow(root, 1)
    
    def download_thread():
        try:
            progress_window.update_progress(f"开始下载: 路径={path}, 关键字={keyword}, 屏蔽.QB={exclude_qb}, 精确匹配={exact_match}")
            
            result = _run_download_job(
                keyword,
                path,
                directory,
                exclude_qb,
                exact_match,
                progress_window.update_progress,
            )
            
            summary = _build_download_summary(result)
            progress_window.complete(summary)
            
        except Exception as e:
            progress_window.update_progress(f"下载出错: {str(e)}")
            msg.showerror("错误", f"下载失败: {str(e)}")
    
    threading.Thread(target=download_thread, daemon=True).start()


def handle_batch_download():
    """处理批量下载（从Excel）"""
    # 选择Excel文件
    excel_path = filedialog.askopenfilename(
        title="选择Excel文件",
        filetypes=[("Excel files", "*.xlsx *.xls"), ("All files", "*.*")]
    )
    
    if not excel_path:
        return
    
    # 选择保存目录
    base_directory = filedialog.askdirectory(title="选择保存目录")
    if not base_directory:
        return

    exclude_qb, exact_match = _get_download_flags()
    
    try:
        # 读取Excel
        tasks = read_excel_batch(excel_path)
        
        if not tasks:
            msg.showwarning("警告", "Excel文件中没有有效的任务")
            return
        
        # 确认
        confirm = msg.askyesno(
            "确认批量下载",
            f"找到 {len(tasks)} 个下载任务\n\n"
            f"示例:\n"
            f"  Lot: {tasks[0]['lot']}\n"
            f"  月份: {tasks[0]['month']}\n"
            f"  机台: {tasks[0]['tester']}\n\n"
            f"是否开始下载？(屏蔽 .QB: {'是' if exclude_qb else '否'}, 精确匹配: {'是' if exact_match else '否'})"
        )
        
        if not confirm:
            return
        
        # 创建进度窗口
        progress_window = DownloadProgressWindow(root, len(tasks))
        
        def batch_download_thread():
            try:
                total_downloaded = 0
                total_failed = 0
                
                for idx, task in enumerate(tasks, 1):
                    lot = task['lot']
                    month = task['month']
                    tester = task['tester']
                    
                    # 构建路径和关键字
                    s3_path = build_s3_path(month, tester)
                    keyword = lot  # 使用lot作为关键字
                    
                    # 为每个任务创建子目录
                    task_dir = _prepare_batch_task_directory(base_directory, lot, month, tester)
                    
                    progress_window.update_progress(
                        f"[{idx}/{len(tasks)}] 开始下载: Lot={lot}, Month={month}, Tester={tester}, 屏蔽.QB={exclude_qb}, 精确匹配={exact_match}",
                        idx - 1
                    )
                    progress_window.set_current_file(f"{lot} - {tester}")
                    
                    # 下载
                    result = _run_download_job(
                        keyword,
                        s3_path,
                        task_dir,
                        exclude_qb,
                        exact_match,
                        lambda message: progress_window.update_progress(f"  {message}", idx - 1),
                    )
                    
                    total_downloaded += result['downloaded']
                    total_failed += result['failed']
                    
                    progress_window.update_progress(
                        f"[{idx}/{len(tasks)}] 完成: 成功={result['downloaded']}, 失败={result['failed']}",
                        idx
                    )
                
                summary = f"批量下载完成!\n总计: {len(tasks)} 个任务\n成功: {total_downloaded} 个文件\n失败: {total_failed} 个文件"
                progress_window.complete(summary)
                
            except Exception as e:
                progress_window.update_progress(f"批量下载出错: {str(e)}")
                msg.showerror("错误", f"批量下载失败: {str(e)}")
        
        threading.Thread(target=batch_download_thread, daemon=True).start()
        
    except Exception as e:
        msg.showerror("错误", f"处理Excel文件失败: {str(e)}")


def handle_contact_parse():
    """处理 Contact 解析（复用下载后的目录）"""
    input_dir = filedialog.askdirectory(title="选择下载后的 Lot 根目录")
    if not input_dir:
        return

    output_dir = filedialog.askdirectory(title="选择 Contact 解析结果输出目录")
    if not output_dir:
        return

    workers = simpledialog.askinteger(
        "并发线程数",
        "请输入 Contact 解析线程数（1-16）:",
        parent=root,
        minvalue=1,
        maxvalue=16,
        initialvalue=4,
    )
    if workers is None:
        return

    input_path = Path(input_dir)
    parser = ContactLogParser(max_workers=workers)
    lot_folders = [p for p in input_path.iterdir() if p.is_dir()]
    if not lot_folders:
        msg.showwarning("无数据", "所选目录下未找到 Lot 子目录")
        return

    progress_window = DownloadProgressWindow(root, len(lot_folders))

    def parse_thread():
        try:
            total = len(lot_folders)
            progress_window.update_progress(f"发现 {total} 个 lot，开始解析")

            def on_progress(message: str, idx: int, total_count: int) -> None:
                progress_window.update_progress(f"[{idx}/{total_count}] {message}", idx)

            records = parser.parse_root_folder(input_path, progress_callback=on_progress)

            if not records:
                progress_window.complete("Contact 解析完成，但未提取到记录")
                return

            output_file = ContactLogParser.export_records(records, Path(output_dir))
            progress_window.complete(f"Contact 解析完成，导出 {len(records)} 条记录")
            msg.showinfo("完成", f"Contact 结果已导出:\n{output_file}")
        except Exception as exc:
            progress_window.update_progress(f"Contact 解析异常: {exc}")
            msg.showerror("错误", f"Contact 解析失败: {exc}")

    threading.Thread(target=parse_thread, daemon=True).start()


def _get_theme_colors() -> Dict[str, str]:
    return {
        "bg": "#F7F8FA",
        "card": "#FFFFFF",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "text": "#111827",
        "muted": "#6B7280",
        "success": "#10B981",
        "warning": "#F59E0B",
        "border": "#E5E7EB",
        "input_bg": "#F9FAFB",
        "input_border": "#D1D5DB",
    }


def _setup_styles(colors: Dict[str, str]) -> None:
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("TFrame", background=colors["bg"])
    style.configure("Card.TFrame", background=colors["card"], relief="flat")
    style.configure("TLabel", background=colors["bg"], foreground=colors["text"], font=("Segoe UI", 10))
    style.configure("Title.TLabel", background=colors["bg"], foreground=colors["text"], font=("Segoe UI", 20, "bold"))
    style.configure("SubTitle.TLabel", background=colors["bg"], foreground=colors["muted"], font=("Segoe UI", 10))
    style.configure("CardTitle.TLabel", background=colors["card"], foreground=colors["text"], font=("Segoe UI", 12, "bold"))
    style.configure("Section.TLabel", background=colors["card"], foreground=colors["muted"], font=("Segoe UI", 9, "bold"))


def _create_card(parent: tk.Widget, colors: Dict[str, str], padx: int = 20, pady: int = 20) -> tk.Frame:
    card = tk.Frame(parent, bg=colors["card"], padx=padx, pady=pady, highlightthickness=1, highlightbackground=colors["border"])
    card.pack(fill="x", pady=15)
    return card


def create_gui():
    """创建GUI界面 - 扁平现代化风格（北美企业审美）"""
    global root, keyword_entry, path_entry, ssl_verify_var, exclude_qb_var, exact_match_var, s3

    colors = _get_theme_colors()

    root = tk.Tk()
    root.title("DLlog Downloader")
    root.geometry("860x720")
    root.configure(bg=colors["bg"])

    _setup_styles(colors)
    init_s3_client()

    main_canvas = tk.Canvas(root, bg=colors["bg"], highlightthickness=0)
    scrollbar = ttk.Scrollbar(root, orient="vertical", command=main_canvas.yview)
    scrollable_frame = tk.Frame(main_canvas, bg=colors["bg"])
    scrollable_frame.bind("<Configure>", lambda e: main_canvas.configure(scrollregion=main_canvas.bbox("all")))
    main_canvas.create_window((0, 0), window=scrollable_frame, anchor="nw", width=800)
    main_canvas.configure(yscrollcommand=scrollbar.set)
    main_canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    padding_frame = tk.Frame(scrollable_frame, bg=colors["bg"], padx=36, pady=28)
    padding_frame.pack(fill="both", expand=True)

    ttk.Label(padding_frame, text="DLlog Downloader", style="Title.TLabel").pack(anchor="w")
    ttk.Label(
        padding_frame,
        text="Download logs + parse contact in one place.",
        style="SubTitle.TLabel",
    ).pack(anchor="w", pady=(4, 18))
    tk.Frame(padding_frame, bg=colors["border"], height=1).pack(fill="x", pady=(0, 18))

    ssl_card = _create_card(padding_frame, colors, padx=20, pady=15)
    ttk.Label(ssl_card, text="Download Settings", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 6))
    ttk.Label(
        ssl_card,
        text="Connection, filters, and matching behavior for this session.",
        style="SubTitle.TLabel",
        background=colors["card"],
    ).pack(anchor="w", pady=(0, 10))

    ssl_row1 = tk.Frame(ssl_card, bg=colors["card"])
    ssl_row1.pack(fill="x", pady=2)
    ssl_verify_var = tk.BooleanVar(value=not ssl_verify)
    tk.Checkbutton(
        ssl_row1,
        text=" Ignore SSL certificate verification",
        variable=ssl_verify_var,
        command=update_ssl_verify,
        bg=colors["card"],
        activebackground=colors["card"],
        font=("Segoe UI", 10),
        fg=colors["text"],
        activeforeground=colors["text"],
        selectcolor=colors["card"],
    ).pack(side="left")
    tk.Button(
        ssl_row1,
        text="Test S3 Connection",
        command=check_connection,
        bg=colors["success"],
        fg="white",
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        padx=15,
        pady=6,
        activebackground="#059669",
    ).pack(side="right")

    ssl_row2 = tk.Frame(ssl_card, bg=colors["card"])
    ssl_row2.pack(fill="x", pady=(5, 0))
    exclude_qb_var = tk.BooleanVar(value=True)
    tk.Checkbutton(
        ssl_row2,
        text=" Exclude files with .QB tag",
        variable=exclude_qb_var,
        bg=colors["card"],
        activebackground=colors["card"],
        font=("Segoe UI", 10),
        fg=colors["text"],
        activeforeground=colors["text"],
        selectcolor=colors["card"],
    ).pack(side="left", padx=(0, 20))
    exact_match_var = tk.BooleanVar(value=False)
    tk.Checkbutton(
        ssl_row2,
        text=" Exact LOT match (starts with LOT and not followed by '.')",
        variable=exact_match_var,
        bg=colors["card"],
        activebackground=colors["card"],
        font=("Segoe UI", 10),
        fg=colors["text"],
        activeforeground=colors["text"],
        selectcolor=colors["card"],
    ).pack(side="left")

    single_card = _create_card(padding_frame, colors)
    ttk.Label(single_card, text="1. Single Download", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 15))
    ttk.Label(single_card, text="Lot / Keyword", background=colors["card"], style="Section.TLabel").pack(anchor="w")
    keyword_entry = tk.Text(
        single_card,
        height=2,
        font=("Segoe UI", 10),
        bg=colors["input_bg"],
        relief="flat",
        highlightthickness=1,
        highlightbackground=colors["input_border"],
        highlightcolor=colors["accent"],
    )
    keyword_entry.pack(fill="x", pady=(6, 14))
    ttk.Label(single_card, text="S3 Path", background=colors["card"], style="Section.TLabel").pack(anchor="w")
    path_entry = tk.Text(
        single_card,
        height=2,
        font=("Segoe UI", 10),
        bg=colors["input_bg"],
        relief="flat",
        highlightthickness=1,
        highlightbackground=colors["input_border"],
        highlightcolor=colors["accent"],
    )
    path_entry.pack(fill="x", pady=(6, 16))
    tk.Button(
        single_card,
        text="Start Single Download",
        command=handle_single_download,
        bg=colors["accent"],
        fg="white",
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        padx=30,
        pady=8,
        activebackground=colors["accent_hover"],
    ).pack(pady=5)

    batch_card = _create_card(padding_frame, colors)
    ttk.Label(batch_card, text="2. Batch Download (Excel)", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))
    tk.Label(
        batch_card,
        text="Excel format: LOTNUMBER | Month | TESTER",
        justify="left",
        font=("Segoe UI", 9),
        fg=colors["muted"],
        bg=colors["card"],
    ).pack(anchor="w", pady=(0, 15))
    tk.Button(
        batch_card,
        text="Select Excel and Start Batch Download",
        command=handle_batch_download,
        bg=colors["warning"],
        fg="white",
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        padx=30,
        pady=8,
        activebackground="#D97706",
    ).pack(pady=5)

    contact_card = _create_card(padding_frame, colors)
    ttk.Label(contact_card, text="3. Contact Parsing (from downloaded logs)", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))
    tk.Label(
        contact_card,
        text="Select lot root folder and export path to generate contact_summary_*.xlsx",
        justify="left",
        font=("Segoe UI", 9),
        fg=colors["muted"],
        bg=colors["card"],
    ).pack(anchor="w", pady=(0, 15))
    tk.Button(
        contact_card,
        text="Start Contact Parsing",
        command=handle_contact_parse,
        bg="#0EA5A4",
        fg="white",
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        padx=30,
        pady=8,
        activebackground="#0B8E8D",
    ).pack(pady=5)

    tk.Label(
        padding_frame,
        text="Ready",
        font=("Segoe UI", 9),
        fg=colors["muted"],
        bg=colors["bg"],
    ).pack(pady=20)

    def _on_mousewheel(event):
        main_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    root.bind_all("<MouseWheel>", _on_mousewheel)


if __name__ == "__main__":
    create_gui()
    root.mainloop()
