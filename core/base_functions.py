import pandas as pd
from typing import List, Optional
from datetime import datetime
from data.db_connector import DBConnector

class BaseFunctions:
    """
    迁移自 Excel (TestOps Lot Yield Tool) 的核心查询逻辑
    特点：SQL 结构固定，仅参数可变。稳定、可控。
    """
    def __init__(self, db: DBConnector):
        self.db = db

    def get_summary_basic(self, 
                          area: str = "Memory",  # Memory / System
                          lot_ids: Optional[List[str]] = None,
                          device: Optional[str] = None,
                          step_list: Optional[List[str]] = None,
                          tester_list: Optional[List[str]] = None,
                          start_time: Optional[str] = None,
                          end_time: Optional[str] = None,
                          lot_type_prefix: Optional[str] = None) -> pd.DataFrame:
        """
        对应 VBA: SQLGetSUM_Basic
        核心逻辑：
        1. 区分 MTSUM/STSUM 表
        2. 根据输入条件拼装 WHERE 子句
        3. 必须按 SUMFILE 排序
        """
        # 1. 表名选择
        if area.lower() == "system":
            table = self.db.tables["STSum_Basic"]
            # ST 特有的列
            extra_cols = ", [FW], [FWUPGRADE], [AVERAGETT], [REVISION]"
        else:
            table = self.db.tables["MTSum_Basic"]
            extra_cols = ", [TOTALTT], [TOUCHDOWN]"

        # 2. 基础 SQL 骨架 (复刻 VBA 逻辑)
        sql = f"""
        SELECT A.[SUMFILE], A.[DEVICE], A.[LOTNUMBER], A.[STEPNAME], A.[TESTROUND], 
               A.[STARTTIME], A.[ENDTIME], A.[LOADTIME] as "DB UPLOAD TIME",
               A.[PGM], A.[TESTER], A.[HIFIX], A.[YIELD],
               A.[TOTAL], A.[BIN1], A.[BIN2], A.[BIN3], A.[BIN4], 
               A.[BIN5], A.[BIN6], A.[BIN7], A.[BIN8]
               {extra_cols}
        FROM {table} A
        WHERE 1=1
        """
        params = {}

        # 3. 动态条件拼接
        # By Lot ID (优先级最高)
        if lot_ids:
            placeholders = ", ".join([f":lot{i}" for i in range(len(lot_ids))])
            sql += f" AND A.[LOTNUMBER] IN ({placeholders})"
            for i, val in enumerate(lot_ids):
                params[f"lot{i}"] = val
        
        # By Device
        elif device:
            sql += " AND A.[DEVICE] LIKE :device"
            params["device"] = f"{device}%"
            
            # 只有在非 ByLot 模式下才应用时间过滤 (参考 VBA)
            if start_time and end_time:
                sql += " AND A.[ENDTIME] >= :start_time AND A.[ENDTIME] <= :end_time"
                params["start_time"] = start_time
                params["end_time"] = end_time

        # Filter: Step
        if step_list:
            placeholders = ", ".join([f":step{i}" for i in range(len(step_list))])
            sql += f" AND A.[STEPNAME] IN ({placeholders})"
            for i, val in enumerate(step_list):
                params[f"step{i}"] = val

        # Filter: Tester
        if tester_list:
            placeholders = ", ".join([f":tester{i}" for i in range(len(tester_list))])
            sql += f" AND A.[TESTER] IN ({placeholders})"
            for i, val in enumerate(tester_list):
                params[f"tester{i}"] = val

        # Filter: Lot Type (e.g. 'E', 'M')
        if lot_type_prefix:
            sql += " AND A.[LOTNUMBER] LIKE :lot_prefix"
            params["lot_prefix"] = f"{lot_type_prefix}%"

        sql += " ORDER BY A.[SUMFILE] ASC"

        try:
            with self.db.engine.connect() as conn:
                from sqlalchemy import text
                df = pd.read_sql(text(sql), conn, params=params)
            return df
        except Exception as e:
            print(f"BaseFunction Query Failed: {e}")
            return pd.DataFrame()

    def get_summary_tb(self, sumfile_list: List[str], area: str = "Memory") -> pd.DataFrame:
        """
        对应 VBA: SQLGetSUM_TB
        查询 Test Block (Softbin/Failure) 详情
        """
        if not sumfile_list:
            return pd.DataFrame()

        # 表名选择
        table = self.db.tables["STSum_TB"] if area.lower() == "system" else self.db.tables["MTSum_TB"]
        col_name = "ITEM" if area.lower() == "system" else "TB"
        val_col = "VALUE" if area.lower() == "system" else "COUNT"

        # 简化处理：一次性拉取，不分批 (Python 内存通常够用)
        # 注意：SQL Server 参数上限通常为 2100，如果 sumfile 太多需分批
        
        # 这里为了演示，假设不超过限制。实际应加 batch 逻辑
        placeholders = ", ".join([f":sf{i}" for i in range(len(sumfile_list))])
        
        sql = f"""
        SELECT [SUMFILE], [{col_name}] as TB_NAME, [{val_col}] as TB_COUNT
        FROM {table}
        WHERE [SUMFILE] IN ({placeholders})
        """
        params = {f"sf{i}": sf for i, sf in enumerate(sumfile_list)}

        try:
            with self.db.engine.connect() as conn:
                from sqlalchemy import text
                df = pd.read_sql(text(sql), conn, params=params)
            return df
        except Exception as e:
            print(f"TB Query Failed: {e}")
            return pd.DataFrame()

