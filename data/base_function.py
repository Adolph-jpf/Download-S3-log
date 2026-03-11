import pandas as pd
from typing import List, Optional, Dict
from sqlalchemy import text
from data.db_connector import DBConnector

class BaseFunction:
    """
    移植 Excel 核心逻辑：基于固定模板和结构化参数构造 SQL。
    对应 Excel 中的手动选择模式 (Strategy A)。
    """
    def __init__(self, db_connector: DBConnector):
        self.db = db_connector

    def build_summary_sql(self, 
                          lot: List[str] = None,
                          product: List[str] = None,
                          step: List[str] = None,
                          tester: List[str] = None,
                          start_date: str = None,
                          end_date: str = None,
                          is_system_test: bool = True,
                          **kwargs) -> str:
        """
        对应 VBA 的 SQLGetSUM_Basic 逻辑。
        """
        table = self.db.tables["STSum_Basic"] if is_system_test else self.db.tables["MTSum_Basic"]
        
        # 基础 SELECT 模板
        sql = f"SELECT * FROM {table} WHERE 1=1"
        
        if lot:
            lots_str = ", ".join([f"'{l}'" for l in lot])
            sql += f" AND LOTNUMBER IN ({lots_str})"
            
        if product:
            dev_str = ", ".join([f"'{d}'" for d in product])
            sql += f" AND DEVICE IN ({dev_str})"
            
        if step:
            step_str = ", ".join([f"'{s}'" for s in step])
            sql += f" AND STEPNAME IN ({step_str})"
            
        if tester:
            tester_str = ", ".join([f"'{t}'" for t in tester])
            sql += f" AND TESTER IN ({tester_str})"
            
        if start_date and end_date and start_date != "" and end_date != "":
            sql += f" AND ENDTIME BETWEEN '{start_date} 08:30:00' AND '{end_date} 08:30:00'"
            
        sql += " ORDER BY ENDTIME ASC"
        return sql

    def execute_summary_query(self, params: Dict) -> pd.DataFrame:
        """
        执行基于参数的查询，并处理 Softbin 展平逻辑。
        """
        # 1. 获取基础汇总数据
        sql = self.build_summary_sql(**params)
        
        try:
            with self.db.engine.connect() as conn:
                df_basic = pd.read_sql(text(sql), conn)
            
            if df_basic.empty:
                return df_basic

            # 2. 如果需要 Softbin，执行展平逻辑 (Pivot)
            if params.get("need_softbin"):
                sumfiles = df_basic["SUMFILE"].tolist()
                # 调用 db_connector 获取原始 TB 数据 (ALL items)
                df_tb = self.db.get_detailed_items(sumfiles)
                
                if not df_tb.empty:
                    # 将 CAT- 替换为 T- 以匹配 lot.xlsx 风格
                    df_tb['ITEM'] = df_tb['ITEM'].apply(lambda x: x.replace('CAT-', 'T-') if str(x).startswith('CAT-') else x)
                    
                    # 透视表：将行转列
                    # 注意：如果同一 SUMFILE 有重复 ITEM，pivot 会报错。使用 pivot_table 处理重复项。
                    df_pivot = df_tb.pivot_table(index='SUMFILE', columns='ITEM', values='VALUE', aggfunc='first').fillna(0)
                    
                    # 合并主表与透视后的 TB 表
                    df_final = df_basic.merge(df_pivot, on='SUMFILE', how='left').fillna(0)
                    return df_final
                
            return df_basic
        except Exception as e:
            print(f"Query execution failed: {e}")
            raise e

    def get_top_failures(self, df: pd.DataFrame, top_n: int = 5) -> pd.DataFrame:
        """
        分析逻辑：计算 Top Failure。
        """
        if df.empty: return pd.DataFrame()
        
        # 优先从展平后的 T- 列找
        softbin_cols = [c for c in df.columns if str(c).startswith('T-')]
        if softbin_cols:
            # 排除 Pass Bin (T-0000010000)
            fail_cols = [c for c in softbin_cols if '0000010000' not in str(c)]
            failure_sums = df[fail_cols].sum().sort_values(ascending=False).head(top_n)
            return failure_sums.reset_index().rename(columns={"index": "Softbin", 0: "Count"})
        
        # 退而求其次找 BIN2-8
        bin_cols = [f"BIN{i}" for i in range(2, 9)]
        available_bins = [c for c in bin_cols if c in df.columns]
        failure_sums = df[available_bins].sum().sort_values(ascending=False).head(top_n)
        return failure_sums.reset_index().rename(columns={"index": "Bin", 0: "Count"})
