"""
Contact parser core module
==========================
Pure parsing logic for contact logs without GUI dependencies.
"""

from __future__ import annotations

import argparse
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import pandas as pd


START_MARKER = "####### T5851 UFS EAGLE PROGRAM #######"
RESULT_PREFIX = "DUT1 -- soft bin 0x"
START_TEST_PREFIX = "Start Test tb_Contact"
LOWER_DIODE_PREFIX = "Lower Diode Test"
RANGE_PREFIX = "Range:"

PIN_VALUE_RE = re.compile(r"\[\s*([A-Z0-9]+)\s*\]\s*=\s*([-\d\.]+)")
SITE_RE = re.compile(r"S(\d{4})", re.IGNORECASE)


@dataclass
class UnitRecord:
    lot: str
    test_round: str
    record_id: str
    pin: str
    value: str
    softbin: str
    hardbin: str


def ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def list_lot_folders(root_folder: Path) -> List[Path]:
    return [p for p in root_folder.iterdir() if p.is_dir()]


def list_zip_files(lot_folder: Path) -> List[Path]:
    return [p for p in lot_folder.iterdir() if p.is_file() and p.suffix.lower() == ".zip"]


def sort_zips_by_size(zip_files: List[Path]) -> List[Path]:
    return sorted(zip_files, key=lambda p: p.stat().st_size, reverse=True)


def extract_site_number(filename: str) -> str:
    matches = SITE_RE.findall(filename)
    return matches[-1] if matches else "0000"


def parse_soft_hard_bin(line: str) -> Tuple[str, str]:
    softbin = ""
    hardbin = ""
    if line.startswith(RESULT_PREFIX):
        remainder = line[len(RESULT_PREFIX):]
        softbin = remainder[:10].strip()
    lower = line.lower()
    idx = lower.find("hard bin")
    if idx >= 0:
        tail = line[idx + len("hard bin"):].strip()
        if tail:
            hardbin = tail.split()[0]
    return softbin, hardbin


def parse_contact_block(lines: List[str], start_idx: int, end_idx: int) -> List[Tuple[str, str]]:
    contact_start = None
    for i in range(start_idx, min(end_idx + 1, len(lines))):
        if lines[i].startswith(START_TEST_PREFIX):
            contact_start = i
            break
    if contact_start is None:
        return []

    search_end = min(contact_start + 14, end_idx)
    lower_idx = None
    for i in range(contact_start + 1, search_end + 1):
        if lines[i].startswith(LOWER_DIODE_PREFIX):
            lower_idx = i
            break
    if lower_idx is None:
        return []

    range_idx = None
    for i in range(lower_idx + 1, search_end + 1):
        if lines[i].startswith(RANGE_PREFIX):
            range_idx = i
            break
    if range_idx is None:
        return []

    results: List[Tuple[str, str]] = []
    pin_start = range_idx + 1
    pin_end = min(range_idx + 10, end_idx)
    for i in range(pin_start, pin_end + 1):
        match = PIN_VALUE_RE.search(lines[i])
        if not match:
            continue
        pin = match.group(1).strip()
        value = match.group(2).strip()
        results.append((pin, value))
    return results


def parse_txt_content(content: str, lot: str, test_round: str, site_number: str) -> List[UnitRecord]:
    lines = content.splitlines()
    records: List[UnitRecord] = []
    unit_start_indices: List[int] = []
    for idx, line in enumerate(lines):
        if line.startswith(START_MARKER):
            unit_start_indices.append(idx)

    td_index = 0
    for start_idx in unit_start_indices:
        end_idx = None
        for i in range(start_idx + 1, len(lines)):
            if lines[i].startswith(RESULT_PREFIX):
                end_idx = i
                break
        if end_idx is None:
            continue
        td_index += 1
        softbin, hardbin = parse_soft_hard_bin(lines[end_idx])

        pins = parse_contact_block(lines, start_idx, end_idx)
        if not pins:
            continue
        record_id = f"{lot}-{test_round}-TD{td_index}-{site_number}"
        for pin, value in pins:
            records.append(
                UnitRecord(
                    lot=lot,
                    test_round=test_round,
                    record_id=record_id,
                    pin=pin,
                    value=value,
                    softbin=softbin,
                    hardbin=hardbin,
                )
            )
    return records


def read_zip_text(zip_file: Path, member_name: str) -> str:
    with zipfile.ZipFile(zip_file) as zf:
        with zf.open(member_name) as f:
            raw = f.read()
    try:
        return raw.decode("utf-8", errors="ignore")
    except Exception:
        return raw.decode("latin-1", errors="ignore")


def parse_zip_file(zip_file: Path, lot: str, test_round: str) -> List[UnitRecord]:
    records: List[UnitRecord] = []
    with zipfile.ZipFile(zip_file) as zf:
        members = [m for m in zf.namelist() if m.lower().endswith(".txt")]
    for member in members:
        site_number = extract_site_number(Path(member).name)
        content = read_zip_text(zip_file, member)
        records.extend(parse_txt_content(content, lot, test_round, site_number))
    return records


def parse_lot_folder(lot_folder: Path) -> List[UnitRecord]:
    lot = lot_folder.name
    zip_files = sort_zips_by_size(list_zip_files(lot_folder))
    if not zip_files:
        return []
    all_records: List[UnitRecord] = []
    for idx, zip_file in enumerate(zip_files, 1):
        test_round = ordinal(idx)
        all_records.extend(parse_zip_file(zip_file, lot, test_round))
    return all_records


def export_to_excel(records: List[UnitRecord], output_path: Path) -> None:
    rows = [
        {
            "Lot Number": r.lot,
            "Test Round": r.test_round,
            "RecordID": r.record_id,
            "Pin": r.pin,
            "Value": r.value,
            "Softbin": r.softbin,
            "Hardbin": r.hardbin,
        }
        for r in records
    ]
    df = pd.DataFrame(rows)
    df.to_excel(output_path, index=False)


class ContactLogParser:
    """Reusable parser service for GUI and downloader integration."""

    def __init__(self, max_workers: int = 4):
        self.max_workers = max(1, int(max_workers))

    def parse_root_folder(
        self,
        input_dir: Path,
        progress_callback: Optional[Callable[[str, int, int], None]] = None,
    ) -> List[UnitRecord]:
        lot_folders = list_lot_folders(input_dir)
        total = len(lot_folders)
        if total == 0:
            return []

        records: List[UnitRecord] = []
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_map = {executor.submit(parse_lot_folder, lot): lot for lot in lot_folders}
            for idx, future in enumerate(as_completed(future_map), 1):
                lot = future_map[future]
                try:
                    lot_records = future.result()
                    records.extend(lot_records)
                    if progress_callback:
                        progress_callback(f"{lot.name}: {len(lot_records)} records", idx, total)
                except Exception as exc:
                    if progress_callback:
                        progress_callback(f"{lot.name}: error {exc}", idx, total)
        return records

    @staticmethod
    def export_records(records: List[UnitRecord], output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / f"contact_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        export_to_excel(records, output_file)
        return output_file


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Contact log parser CLI")
    parser.add_argument("--input-dir", required=True, help="Root folder that contains lot subfolders")
    parser.add_argument("--output-dir", required=True, help="Output directory for contact summary xlsx")
    parser.add_argument("--workers", type=int, default=4, help="Worker count for lot parsing")
    return parser


def run_cli(args: argparse.Namespace) -> int:
    input_dir = Path(args.input_dir).expanduser()
    output_dir = Path(args.output_dir).expanduser()

    if not input_dir.exists() or not input_dir.is_dir():
        print(f"Input dir not found: {input_dir}")
        return 1

    parser = ContactLogParser(max_workers=args.workers)

    def on_progress(message: str, idx: int, total: int) -> None:
        print(f"[{idx}/{total}] {message}")

    records = parser.parse_root_folder(input_dir, progress_callback=on_progress)
    if not records:
        print("No records extracted.")
        return 2

    output_file = ContactLogParser.export_records(records, output_dir)
    print(f"Done. Exported {len(records)} records to: {output_file}")
    return 0


def main() -> None:
    args = build_arg_parser().parse_args()
    raise SystemExit(run_cli(args))


if __name__ == "__main__":
    main()
