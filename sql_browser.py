import sys
import os
import tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd
import threading

# 确保能找到项目模块
sys.path.append(os.getcwd())
from data.db_connector import DBConnector
from core.config import DB_CONFIG

class SQLBrowser:
    def __init__(self, root):
        self.root = root
        self.root.title("DLlog SQL Browser (Debug Tool)")
        self.root.geometry("1000x700")
        
        self.db = None
        self._setup_ui()

    def _setup_ui(self):
        # 1. 控制栏
        ctrl_frame = tk.Frame(self.root, pady=10)
        ctrl_frame.pack(fill="x", padx=10)
        
        tk.Label(ctrl_frame, text="环境:").pack(side="left")
        self.env_combo = ttk.Combobox(ctrl_frame, values=list(DB_CONFIG.keys()), state="readonly")
        self.env_combo.set("testops_prod")
        self.env_combo.pack(side="left", padx=5)
        
        self.exec_btn = tk.Button(ctrl_frame, text="执行 SQL (F5)", command=self.on_execute, bg="#4caf50", fg="white", padx=20)
        self.exec_btn.pack(side="left", padx=10)
        
        self.export_btn = tk.Button(ctrl_frame, text="导出 CSV", command=self.on_export, state="disabled")
        self.export_btn.pack(side="left")

        # 2. SQL 编辑区
        edit_frame = tk.LabelFrame(self.root, text="输入 SQL 语句", padx=5, pady=5)
        edit_frame.pack(fill="x", padx=10, pady=5)
        
        self.sql_text = tk.Text(edit_frame, height=10, font=("Consolas", 11))
        self.sql_text.pack(fill="both", expand=True)
        self.sql_text.insert("1.0", "SELECT TOP 100 * FROM STSUM_BASIC\nWHERE LOTNUMBER = 'M2543T0D92'")
        self.sql_text.bind("<F5>", lambda e: self.on_execute())

        # 3. 结果展示区
        res_frame = tk.LabelFrame(self.root, text="查询结果", padx=5, pady=5)
        res_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # 滚动条表格
        self.tree_scroll_y = ttk.Scrollbar(res_frame)
        self.tree_scroll_y.pack(side="right", fill="y")
        self.tree_scroll_x = ttk.Scrollbar(res_frame, orient="horizontal")
        self.tree_scroll_x.pack(side="bottom", fill="x")
        
        self.tree = ttk.Treeview(res_frame, 
                                yscrollcommand=self.tree_scroll_y.set, 
                                xscrollcommand=self.tree_scroll_x.set)
        self.tree.pack(fill="both", expand=True)
        
        self.tree_scroll_y.config(command=self.tree.yview)
        self.tree_scroll_x.config(command=self.tree.xview)
        
        self.status_var = tk.StringVar(value="准备就绪")
        tk.Label(self.root, textvariable=self.status_var, bd=1, relief="sunken", anchor="w").pack(side="bottom", fill="x")

    def on_execute(self):
        sql = self.sql_text.get("1.0", "end").strip()
        if not sql: return
        
        env = self.env_combo.get()
        self.status_var.set(f"正在连接 {env} 并执行查询...")
        self.exec_btn.config(state="disabled")
        
        threading.Thread(target=self._query_worker, args=(env, sql), daemon=True).start()

    def _query_worker(self, env, sql):
        try:
            # 每次重新创建连接以防超时
            self.db = DBConnector(env=env, auto_failover=False)
            with self.db.engine.connect() as conn:
                df = pd.read_sql(sql, conn)
            
            self.last_df = df
            self.root.after(0, lambda: self._update_table(df))
        except Exception as e:
            self.root.after(0, lambda: self._show_error(str(e)))

    def _update_table(self, df):
        self.exec_btn.config(state="normal")
        self.export_btn.config(state="normal")
        self.status_var.set(f"查询成功：返回 {len(df)} 行数据")
        
        # 清空
        self.tree.delete(*self.tree.get_children())
        
        # 更新列
        self.tree["columns"] = list(df.columns)
        self.tree["show"] = "headings"
        for col in df.columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=120, minwidth=50)
        
        # 填充数据 (限 500 行防界面卡死)
        for _, row in df.head(500).iterrows():
            values = [str(v) for v in row.values]
            self.tree.insert("", "end", values=values)

    def _show_error(self, msg):
        self.exec_btn.config(state="normal")
        self.status_var.set("查询失败")
        messagebox.showerror("SQL 错误", msg)

    def on_export(self):
        if hasattr(self, 'last_df'):
            path = "manual_query_result.csv"
            self.last_df.to_csv(path, index=False, encoding="utf-8-sig")
            messagebox.showinfo("导出成功", f"结果已保存至: {os.path.abspath(path)}")

if __name__ == "__main__":
    root = tk.Tk()
    app = SQLBrowser(root)
    root.mainloop()

