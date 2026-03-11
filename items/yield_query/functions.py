"""
Reusable functions for Yield query item.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analysis.yield_calc import YieldAnalyzer
from data.base_function import BaseFunction
from data.db_connector import DBConnector


def create_db(env: str = "testops_prod", site: str = "SDSS", auto_failover: bool = True) -> DBConnector:
    return DBConnector(env=env, site=site, auto_failover=auto_failover)


def run_template_query(db: DBConnector, params: Dict) -> pd.DataFrame:
    service = BaseFunction(db)
    return service.execute_summary_query(params)


def calc_yield(summary_df: pd.DataFrame, by: str = "lot") -> pd.DataFrame:
    analyzer = YieldAnalyzer(summary_df)
    return analyzer.calculate_yield(by=by)
