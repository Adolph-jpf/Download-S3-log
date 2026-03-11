"""
测试下载功能
测试参数: lot M2518TAFDD.01, 月份 202505, 机台 ADH153
"""

import sys
import os
from pathlib import Path

# 设置控制台编码为UTF-8
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 添加当前目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from S3_Download_optimized import (
    init_s3_client,
    download_files_by_keyword,
    check_s3_connection,
    BUCKET_NAME
)

def test_download():
    """测试下载功能"""
    print("=" * 60)
    print("S3下载功能测试")
    print("=" * 60)
    
    # 初始化S3客户端
    print("\n1. 初始化S3客户端...")
    init_s3_client()
    
    # 检查连接
    print("2. 检查S3连接...")
    connection_ok, error_msg = check_s3_connection()
    if not connection_ok:
        print(f"[X] 连接失败: {error_msg}")
        return False
    print("[OK] S3连接正常")
    
    # 测试参数
    lot = "M2518TAFDD.01"
    month = "202505"
    tester = "ADH153"
    s3_path = f"TOP_Data/{month}/STDatalogs_ADH/{tester}"
    keyword = lot
    download_dir = r"C:\Users\1000265829\Documents\My_Project\DLlog\downloads_test"
    
    print(f"\n3. 测试下载参数:")
    print(f"   Lot: {lot}")
    print(f"   月份: {month}")
    print(f"   机台: {tester}")
    print(f"   S3路径: {s3_path}")
    print(f"   关键字: {keyword}")
    print(f"   保存目录: {download_dir}")
    
    # 创建保存目录
    os.makedirs(download_dir, exist_ok=True)
    print(f"\n4. 保存目录已创建: {download_dir}")
    
    # 进度回调
    def progress_callback(message):
        print(f"   {message}")
    
    # 开始下载
    print(f"\n5. 开始下载...")
    print("-" * 60)
    
    try:
        result = download_files_by_keyword(
            BUCKET_NAME,
            s3_path,
            keyword,
            download_dir,
            progress_callback
        )
        
        print("-" * 60)
        print(f"\n6. 下载结果:")
        print(f"   总文件数: {result['total']}")
        print(f"   成功下载: {result['downloaded']}")
        print(f"   失败: {result['failed']}")
        
        if result['files']:
            print(f"\n   文件列表:")
            for file_info in result['files'][:10]:  # 只显示前10个
                print(f"     - {file_info}")
            if len(result['files']) > 10:
                print(f"     ... 还有 {len(result['files']) - 10} 个文件")
        
        if result['downloaded'] > 0:
            print(f"\n[OK] 测试成功! 文件已保存到: {download_dir}")
            return True
        else:
            print(f"\n[!] 未找到匹配的文件")
            return False
            
    except Exception as e:
        print(f"\n[X] 下载过程出错: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_download()
    sys.exit(0 if success else 1)
