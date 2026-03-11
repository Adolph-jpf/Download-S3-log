import pandas as pd
from typing import Dict

class YieldAnalyzer:
    def __init__(self, summary_df: pd.DataFrame, tb_df: pd.DataFrame = None):
        self.df = summary_df
        self.tb_df = tb_df

    def calculate_yield(self, by: str = "lot") -> pd.DataFrame:
        """
        计算良率
        :param by: "lot", "wafer", "tester"
        """
        if self.df.empty:
            return pd.DataFrame()

        # 确保数值类型
        cols = ["TOTAL", "BIN1"]
        for c in cols:
            self.df[c] = pd.to_numeric(self.df[c], errors='coerce').fillna(0)

        if by == "lot":
            grouped = self.df.groupby("LOTNUMBER")[cols].sum()
        elif by == "tester":
            grouped = self.df.groupby("TESTER")[cols].sum()
        else:
            grouped = self.df  # Default no group

        grouped["Yield"] = (grouped["BIN1"] / grouped["TOTAL"] * 100).round(2)
        return grouped.reset_index()

    def get_top_failures(self, top_n: int = 5) -> pd.DataFrame:
        """
        计算 Top N 失效 (基于 Bin2-Bin8)
        """
        if self.df.empty:
            return pd.DataFrame()

        bin_cols = [f"BIN{i}" for i in range(2, 9)]
        # 简单求和
        failures = self.df[bin_cols].sum().sort_values(ascending=False).head(top_n)
        return failures.reset_index().rename(columns={"index": "Bin", 0: "Count"})



