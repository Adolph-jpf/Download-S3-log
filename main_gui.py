import sys
import os
import json
import threading
from tkinter import messagebox, ttk
import tkinter as tk
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# 引入核心模块
# 注意：实际运行时需确保 PYTHONPATH 包含项目根目录
sys.path.append(os.getcwd())
from core.logger import AgentLogger
from core.agent import Agent
from data.db_connector import DBConnector
from data.base_function import BaseFunction

class SmartEngineerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("智能工程助手 (Smart Engineer)")
        self.root.geometry("1200x800")
        
        self.agent = Agent()
        self.logger = AgentLogger()
        self.db = DBConnector(env="testops_prod", site="SDSS", auto_failover=True)
        self.base_func = BaseFunction(self.db)
        
        self._setup_ui()

    def _setup_ui(self):
        # 1. 顶部输入区
        input_frame = tk.Frame(self.root, pady=10)
        input_frame.pack(fill="x", padx=10)
        
        tk.Label(input_frame, text="指令:").pack(side="left")
        self.cmd_entry = tk.Entry(input_frame, width=80)
        self.cmd_entry.pack(side="left", padx=5)
        self.cmd_entry.bind("<Return>", lambda e: self.on_execute())
        
        tk.Button(input_frame, text="执行", command=self.on_execute, bg="#007aff", fg="white").pack(side="left")

        # 2. 中间内容区 (左侧日志/表格，右侧图表)
        content_pane = tk.PanedWindow(self.root, orient="horizontal")
        content_pane.pack(fill="both", expand=True, padx=5, pady=5)
        
        # 左侧：文本输出 + 表格
        left_frame = tk.Frame(content_pane)
        self.log_text = tk.Text(left_frame, height=10)
        self.log_text.pack(fill="x")
        
        self.tree = ttk.Treeview(left_frame)
        self.tree.pack(fill="both", expand=True, pady=5)
        
        content_pane.add(left_frame, width=500)
        
        # 右侧：图表
        self.chart_frame = tk.Frame(content_pane, bg="white")
        content_pane.add(self.chart_frame)

    def log(self, msg):
        self.log_text.insert("end", f"> {msg}\n")
        self.log_text.see("end")

    def on_execute(self):
        text = self.cmd_entry.get().strip()
        if not text: return
        
        self.log(f"用户: {text}")
        self.cmd_entry.delete(0, "end")
        
        # 异步执行
        threading.Thread(target=self._process_task, args=(text,)).start()

    def _process_task(self, text):
        try:
            # 1. 意图解析
            task = self.agent.parse_instruction(text)
            self.logger.log_interaction(text, task)
            
            strategy = task.get("strategy", "B")
            self.root.after(0, lambda: self.log(f"策略: {strategy} | AI 思考: {task.get('reasoning', '')}"))
            
            if strategy == "A":
                self._handle_strategy_a(task)
            else:
                self._handle_strategy_b(task)
                
        except Exception as e:
            self.logger.log_interaction(text, None, error=str(e))
            self.root.after(0, lambda: self.log(f"错误: {str(e)}"))

    def _handle_strategy_a(self, task):
        """
        基于固定模板的查询 (Based Function)，支持配置筛选
        """
        params = task.get("params", {})
        config_filters = params.get("config", {})
        
        # 如果有配置筛选，先反查 Device 列表
        if any(config_filters.values()):
            self.root.after(0, lambda: self.log(f"正在根据配置 {config_filters} 筛选产品..."))
            matched_devices = self.db.get_devices_by_config(config_filters)
            if matched_devices:
                # 合并原有的 product 列表
                existing_products = params.get("product") or []
                params["product"] = list(set(existing_products + matched_devices))
                self.root.after(0, lambda: self.log(f"匹配到 {len(matched_devices)} 个产品"))
            else:
                self.root.after(0, lambda: self.log("未匹配到符合配置的产品"))
                return

        self.root.after(0, lambda: self.log(f"执行模板查询，参数: {params}"))
        
        try:
            df = self.base_func.execute_summary_query(params)
            
            if df.empty:
                self.root.after(0, lambda: self.log("模板查询未找到数据"))
                return

            # 保存 Debug 数据
            sql_used = self.base_func.build_summary_sql(**params)
            self.logger.save_debug_data(sql_used, df)
            
            # 动态选择展示列：主表字段 + Softbin(T-)
            display_cols = ['SUMFILE', 'DEVICE', 'LOTNUMBER', 'STEPNAME', 'YIELD', 'TOTAL', 'BIN1']
            softbin_cols = [c for c in df.columns if str(c).startswith('T-')]
            all_cols = display_cols + softbin_cols
            # 过滤掉不存在的列
            final_cols = [c for c in all_cols if c in df.columns]
            
            # AI 整理与可视化建议
            viz_config = task.get("visualization", {
                "type": "bar",
                "x_axis": "LOTNUMBER",
                "y_axis": "YIELD",
                "title": "Lot Yield (Template Mode)"
            })
            # 如果是 Softbin 查询，调整默认绘图
            if params.get("need_softbin") and softbin_cols:
                # 获取 Top Failure 绘图
                top_fail = self.base_func.get_top_failures(df, top_n=10)
                if not top_fail.empty:
                    viz_config = {
                        "type": "bar",
                        "x_axis": "Softbin",
                        "y_axis": "Count",
                        "title": f"Top 10 Failures for {params.get('lot')}"
                    }
                    self.root.after(0, lambda: self._update_ui_dynamic(top_fail, viz_config))
                else:
                    self.root.after(0, lambda: self._update_ui_dynamic(df[final_cols], viz_config))
            else:
                self.root.after(0, lambda: self._update_ui_dynamic(df[final_cols], viz_config))
            
        except Exception as e:
            error_msg = str(e)
            self.root.after(0, lambda: self.log(f"模板执行失败: {error_msg}"))

    def _handle_strategy_b(self, task):
        """
        AI 介入的动态 SQL (AI Intervened)
        """
        sql = task.get("sql_query")
        if not sql:
            self.root.after(0, lambda: self.log("AI 未生成有效 SQL"))
            return

        self.root.after(0, lambda: self.log(f"执行动态 SQL: {sql}"))
        
        try:
            with self.db.engine.connect() as conn:
                df = pd.read_sql(sql, conn)
            
            if not df.empty:
                self.logger.save_debug_data(sql, df)
            
            if df.empty:
                self.root.after(0, lambda: self.log("动态查询未找到数据"))
                return

            viz_config = task.get("visualization", {})
            self.root.after(0, lambda: self._update_ui_dynamic(df, viz_config))
            
        except Exception as e:
            self.root.after(0, lambda: self.log(f"动态 SQL 执行失败: {e}"))

    def _update_ui_dynamic(self, df, config):
        self.log(f"查询到 {len(df)} 条记录")
        
        # 1. 表格
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = list(df.columns)
        self.tree["show"] = "headings"
        for col in df.columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=100)
        
        for _, row in df.head(100).iterrows():
            self.tree.insert("", "end", values=list(row))

        # 2. 动态图表
        for widget in self.chart_frame.winfo_children():
            widget.destroy()
            
        fig, ax = plt.subplots(figsize=(5, 4))
        
        chart_type = config.get("type", "bar")
        x_col = config.get("x_axis")
        y_col = config.get("y_axis")
        title = config.get("title", "Analysis Result")

        try:
            if x_col in df.columns and y_col in df.columns:
                # 简单处理：确保数值列
                df[y_col] = pd.to_numeric(df[y_col], errors='coerce').fillna(0)
                
                if chart_type == "bar":
                    ax.bar(df[x_col].astype(str), df[y_col])
                elif chart_type == "line":
                    ax.plot(df[x_col].astype(str), df[y_col], marker='o')
                elif chart_type == "pie":
                    ax.pie(df[y_col], labels=df[x_col], autopct='%1.1f%%')
                
                ax.set_title(title)
                ax.set_xlabel(x_col)
                ax.set_ylabel(y_col)
                # 旋转 X 轴标签防止重叠
                plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
                
                canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
                canvas.draw()
                canvas.get_tk_widget().pack(fill="both", expand=True)
            else:
                self.log(f"无法绘图：缺少列 {x_col} 或 {y_col}")
        except Exception as e:
            self.log(f"绘图失败: {e}")

if __name__ == "__main__":
    root = tk.Tk()
    app = SmartEngineerApp(root)
    root.mainloop()



