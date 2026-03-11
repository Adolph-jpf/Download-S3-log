import os
import urllib.parse
from typing import Optional, Dict, Any, List
import pandas as pd
from sqlalchemy import create_engine, text
from core.config import DB_CONFIG, TABLE_MAPPINGS

class DBConnector:
    def __init__(self, env: str = "testops_prod", site: str = "SDSS", auto_failover: bool = True):
        """
        初始化数据库连接，支持自动故障转移
        :param env: 优先连接的环境 testops_prod / testops_eng
        :param site: 固定为 SDSS
        :param auto_failover: 是否自动尝试备用数据库
        """
        self.site = "SDSS"  # 强制固定为 SDSS
        self.tables = TABLE_MAPPINGS["SDSS"]
        self.engine = None
        self.connected_env = None

        # 尝试连接列表
        targets = [env]
        if auto_failover and env == "testops_prod":
            targets.append("testops_eng")
        elif auto_failover and env == "testops_eng":
            targets.append("testops_prod")

        for target_env in targets:
            try:
                self.config = DB_CONFIG.get(target_env)
                if not self.config: 
                    continue
                
                print(f"Trying to connect to {target_env} ({self.config['server']})...")
                engine = self._create_engine()
                
                # 简单测试连接
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                
                self.engine = engine
                self.connected_env = target_env
                print(f"Successfully connected to {target_env}")
                break
            except Exception as e:
                print(f"Failed to connect to {target_env}: {e}")
        
        if not self.engine:
            raise ConnectionError(f"Could not connect to any database targets: {targets}")

    def _create_engine(self):
        """构建 SQLAlchemy Engine"""
        default_pw = {
            "DB_TESTOPS_PASSWORD": "Te5topsr0",
            "DB_TESTOPS_ENG_PASSWORD": "T3stop53ngr0",
            "DB_SPAS_PASSWORD": "sPa540psintel"
        }.get(self.config["password_env"], "")
        
        password = os.getenv(self.config["password_env"], default_pw)
        
        params = urllib.parse.quote_plus(
            f"DRIVER={self.config['driver']};"
            f"SERVER={self.config['server']};"
            f"DATABASE={self.config['database']};"
            f"UID={self.config['user']};"
            f"PWD={password}"
        )
        conn_str = f"mssql+pyodbc:///?odbc_connect={params}"
        return create_engine(conn_str)

    def get_lot_summary(self, 
                        lot_list: List[str] = None, 
                        device: str = None, 
                        step_list: List[str] = None,
                        tester_list: List[str] = None) -> pd.DataFrame:
        table_name = self.tables["STSum_Basic"]
        
        query = f"""
        SELECT [SUMFILE], [DEVICE], [LOTNUMBER], [STEPNAME], [TESTROUND], 
               [STARTTIME], [ENDTIME], [YIELD], [TOTAL], [BIN1], 
               [BIN2], [BIN3], [BIN4], [BIN5], [BIN6], [BIN7], [BIN8], 
               [TESTER], [PGM]
        FROM {table_name}
        WHERE 1=1
        """
        params = {}

        if lot_list:
            placeholders = ", ".join([f":lot{i}" for i in range(len(lot_list))])
            query += f" AND LOTNUMBER IN ({placeholders})"
            for i, lot in enumerate(lot_list):
                params[f"lot{i}"] = lot
        
        if device:
            query += " AND DEVICE LIKE :device"
            params["device"] = f"{device}%"

        if step_list:
            placeholders = ", ".join([f":step{i}" for i in range(len(step_list))])
            query += f" AND STEPNAME IN ({placeholders})"
            for i, step in enumerate(step_list):
                params[f"step{i}"] = step

        if tester_list:
            placeholders = ", ".join([f":tester{i}" for i in range(len(tester_list))])
            query += f" AND TESTER IN ({tester_list})"
            for i, tester in enumerate(tester_list):
                params[f"tester{i}"] = tester

        query += " ORDER BY [SUMFILE] ASC"

        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(query), conn, params=params)
            return df
        except Exception as e:
            print(f"DB Query Failed: {e}")
            return pd.DataFrame()

    def get_detailed_items(self, sumfile_list: List[str]) -> pd.DataFrame:
        """
        获取 STSUM_TB 中的所有详细项 (对应 VBA 展平逻辑)
        """
        if not sumfile_list:
            return pd.DataFrame()

        tb_table = self.tables["STSUM_TB"]
        placeholders = ", ".join([f":sf{i}" for i in range(len(sumfile_list))])
        
        query = f"""
        SELECT [SUMFILE], [ITEM], [VALUE]
        FROM {tb_table}
        WHERE [SUMFILE] IN ({placeholders})
        """
        
        params = {f"sf{i}": sf for i, sf in enumerate(sumfile_list)}
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(query), conn, params=params)
            return df
        except Exception as e:
            print(f"Detailed Items Query Failed: {e}")
            return pd.DataFrame()

    def get_config_list(self, config_type: str, where_clause: str = "") -> List[str]:
        mapping = {
            "package": "DISTINCT LEFT([PACKAGETYPE], LEN([PACKAGETYPE]) - CHARINDEX(' ', REVERSE([PACKAGETYPE])))",
            "tech": "DISTINCT [TECHNOLOGY]",
            "cellbit": "DISTINCT [CELLBIT]",
            "dieqty": "DISTINCT CAST([DIEQTY] AS SMALLINT)",
            "mtech": "DISTINCT [MTECH]"
        }
        
        col = mapping.get(config_type.lower())
        if not col: return []
        
        table = self.tables["R_Product"]
        query = f"SELECT {col} FROM {table} WHERE 1=1 {where_clause} ORDER BY 1 ASC"
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(query), conn)
            return df.iloc[:, 0].dropna().tolist()
        except Exception as e:
            print(f"Get config list failed: {e}")
            return []

    def get_devices_by_config(self, config_params: Dict[str, str]) -> List[str]:
        table_r = self.tables["R_Product"]
        query = f"SELECT DISTINCT [PRODUCT] FROM {table_r} WHERE 1=1"
        
        params = {}
        field_map = {
            "package": "PACKAGETYPE",
            "tech": "TECHNOLOGY",
            "cellbit": "CELLBIT",
            "dieqty": "DIEQTY",
            "mtech": "MTECH"
        }
        
        for key, value in config_params.items():
            db_field = field_map.get(key.lower())
            if db_field and value:
                if key.lower() == "package":
                    query += f" AND {db_field} LIKE :{key}"
                    params[key] = f"{value}%"
                else:
                    query += f" AND {db_field} = :{key}"
                    params[key] = value
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(query), conn, params=params)
            return df["PRODUCT"].tolist()
        except Exception as e:
            print(f"Filter devices failed: {e}")
            return []
