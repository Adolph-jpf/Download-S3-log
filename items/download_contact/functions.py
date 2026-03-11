"""
Reusable functions for Download + Contact item.
This module keeps business logic callable without GUI coupling.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Optional, Callable, Tuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from contact_parser_core import ContactLogParser, UnitRecord
from S3_Download_optimized import (
    BUCKET_NAME,
    build_s3_path,
    download_files_by_keyword,
    normalize_tester,
    read_excel_batch,
)


def normalize_tester_id(tester: str) -> str:
    return normalize_tester(tester)


def read_batch_download_tasks(excel_path: str) -> List[Dict[str, str]]:
    return read_excel_batch(excel_path)


def build_batch_s3_path(month: str, tester: str) -> str:
    return build_s3_path(month, tester)


def run_single_download(
    s3_path: str,
    keyword: str,
    target_dir: str,
    exclude_qb: bool = False,
    exact_match: bool = False,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> Dict[str, any]:
    return download_files_by_keyword(
        BUCKET_NAME,
        s3_path,
        keyword,
        target_dir,
        progress_callback,
        exclude_qb=exclude_qb,
        exact_match=exact_match,
    )


def run_contact_parse(
    input_dir: str,
    output_dir: str,
    workers: int = 4,
    progress_callback: Optional[Callable[[str, int, int], None]] = None,
) -> Tuple[List[UnitRecord], Optional[Path]]:
    parser = ContactLogParser(max_workers=workers)
    records = parser.parse_root_folder(Path(input_dir), progress_callback=progress_callback)
    if not records:
        return records, None
    output_file = ContactLogParser.export_records(records, Path(output_dir))
    return records, output_file
