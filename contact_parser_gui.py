"""
Contact parser GUI
==================
GUI wrapper for contact_parser_core.
"""

from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from contact_parser_core import ContactLogParser, list_lot_folders


class ContactParserGUI:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("DLlog Contact Parser")
        self.root.geometry("980x720")
        self.root.configure(bg="#F7F8FA")

        self.input_dir_var = tk.StringVar()
        self.output_dir_var = tk.StringVar()
        self.max_workers_var = tk.IntVar(value=4)

        self._build_ui()

    def _build_ui(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#F7F8FA")
        style.configure("TLabel", background="#F7F8FA", foreground="#111827", font=("Segoe UI", 10))
        style.configure("Title.TLabel", background="#F7F8FA", foreground="#111827", font=("Segoe UI", 20, "bold"))
        style.configure("SubTitle.TLabel", background="#F7F8FA", foreground="#6B7280", font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background="#FFFFFF", foreground="#111827", font=("Segoe UI", 12, "bold"))
        style.configure("Section.TLabel", background="#FFFFFF", foreground="#6B7280", font=("Segoe UI", 9, "bold"))

        container = tk.Frame(self.root, bg="#F7F8FA", padx=28, pady=22)
        container.pack(fill="both", expand=True)

        title = ttk.Label(container, text="DLlog Contact Parser", style="Title.TLabel")
        title.pack(anchor="w")
        subtitle = ttk.Label(
            container,
            text="Parse contact logs from downloaded lots and export to Excel.",
            style="SubTitle.TLabel",
        )
        subtitle.pack(anchor="w", pady=(4, 18))

        divider = tk.Frame(container, bg="#E5E7EB", height=1)
        divider.pack(fill="x", pady=(0, 18))

        settings = tk.Frame(container, bg="#FFFFFF", padx=20, pady=16, highlightthickness=1, highlightbackground="#E5E7EB")
        settings.pack(fill="x", pady=10)
        ttk.Label(settings, text="Settings", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))

        self._input_row(settings)
        self._output_row(settings)
        self._worker_row(settings)

        actions = tk.Frame(container, bg="#F7F8FA")
        actions.pack(fill="x", pady=12)
        self.start_btn = tk.Button(
            actions,
            text="Start Parsing",
            command=self._on_start,
            bg="#2563EB",
            fg="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=24,
            pady=8,
            activebackground="#1D4ED8",
        )
        self.start_btn.pack(side="left")

        self.status_label = tk.Label(
            actions,
            text="Ready",
            bg="#F7F8FA",
            fg="#6B7280",
            font=("Segoe UI", 9),
        )
        self.status_label.pack(side="right")

        log_card = tk.Frame(container, bg="#FFFFFF", padx=20, pady=16, highlightthickness=1, highlightbackground="#E5E7EB")
        log_card.pack(fill="both", expand=True, pady=10)
        ttk.Label(log_card, text="Run Log", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))

        self.log_text = tk.Text(log_card, height=18, bg="#F9FAFB", fg="#111827", relief="flat")
        self.log_text.pack(fill="both", expand=True)

    def _input_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Input folder (lots)", style="Section.TLabel").pack(anchor="w")
        entry = tk.Entry(row, textvariable=self.input_dir_var, bg="#F9FAFB", relief="flat")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0))
        tk.Button(
            row,
            text="Browse",
            command=self._choose_input_dir,
            bg="#E5E7EB",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="right", pady=(6, 0))

    def _output_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Output folder", style="Section.TLabel").pack(anchor="w")
        entry = tk.Entry(row, textvariable=self.output_dir_var, bg="#F9FAFB", relief="flat")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0))
        tk.Button(
            row,
            text="Browse",
            command=self._choose_output_dir,
            bg="#E5E7EB",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="right", pady=(6, 0))

    def _worker_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Workers (zip parsing)", style="Section.TLabel").pack(anchor="w")
        spin = tk.Spinbox(row, from_=1, to=16, textvariable=self.max_workers_var, width=6)
        spin.pack(side="left", pady=(6, 0))

    def _choose_input_dir(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.input_dir_var.set(folder)

    def _choose_output_dir(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.output_dir_var.set(folder)

    def _log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{timestamp}] {message}\n")
        self.log_text.see("end")

    def _set_status(self, text: str) -> None:
        self.status_label.config(text=text)

    def _on_start(self) -> None:
        input_dir = self.input_dir_var.get().strip()
        output_dir = self.output_dir_var.get().strip()
        if not input_dir or not output_dir:
            messagebox.showerror("Missing Input", "Please select input and output folders.")
            return
        self.start_btn.config(state="disabled")
        self._set_status("Running...")
        self._log("Starting parsing job.")

        threading.Thread(
            target=self._run_parse,
            args=(Path(input_dir), Path(output_dir)),
            daemon=True,
        ).start()

    def _run_parse(self, input_dir: Path, output_dir: Path) -> None:
        try:
            if not list_lot_folders(input_dir):
                self.root.after(0, lambda: messagebox.showwarning("No Lots", "No lot folders found."))
                self.root.after(0, lambda: self.start_btn.config(state="normal"))
                self.root.after(0, lambda: self._set_status("Ready"))
                return

            parser = ContactLogParser(max_workers=int(self.max_workers_var.get()))

            def on_progress(message: str, idx: int, total: int) -> None:
                self.root.after(0, lambda m=message, i=idx, t=total: self._log(f"[{i}/{t}] {m}"))

            records = parser.parse_root_folder(input_dir, progress_callback=on_progress)
            if not records:
                self.root.after(0, lambda: messagebox.showwarning("No Data", "No records extracted."))
                self.root.after(0, lambda: self.start_btn.config(state="normal"))
                self.root.after(0, lambda: self._set_status("Ready"))
                return

            output_file = ContactLogParser.export_records(records, output_dir)
            self.root.after(0, lambda: self._log(f"Exported: {output_file}"))
            self.root.after(0, lambda: messagebox.showinfo("Done", f"Export saved to:\n{output_file}"))
        finally:
            self.root.after(0, lambda: self.start_btn.config(state="normal"))
            self.root.after(0, lambda: self._set_status("Ready"))

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    app = ContactParserGUI()
    app.run()


if __name__ == "__main__":
    main()
"""
Contact parser GUI
==================
GUI wrapper for contact_parser_core.
"""

from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from contact_parser_core import ContactLogParser, list_lot_folders


class ContactParserGUI:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("DLlog Contact Parser")
        self.root.geometry("980x720")
        self.root.configure(bg="#F7F8FA")

        self.input_dir_var = tk.StringVar()
        self.output_dir_var = tk.StringVar()
        self.max_workers_var = tk.IntVar(value=4)

        self._build_ui()

    def _build_ui(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#F7F8FA")
        style.configure("TLabel", background="#F7F8FA", foreground="#111827", font=("Segoe UI", 10))
        style.configure("Title.TLabel", background="#F7F8FA", foreground="#111827", font=("Segoe UI", 20, "bold"))
        style.configure("SubTitle.TLabel", background="#F7F8FA", foreground="#6B7280", font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background="#FFFFFF", foreground="#111827", font=("Segoe UI", 12, "bold"))
        style.configure("Section.TLabel", background="#FFFFFF", foreground="#6B7280", font=("Segoe UI", 9, "bold"))

        container = tk.Frame(self.root, bg="#F7F8FA", padx=28, pady=22)
        container.pack(fill="both", expand=True)

        title = ttk.Label(container, text="DLlog Contact Parser", style="Title.TLabel")
        title.pack(anchor="w")
        subtitle = ttk.Label(
            container,
            text="Parse contact logs from downloaded lots and export to Excel.",
            style="SubTitle.TLabel",
        )
        subtitle.pack(anchor="w", pady=(4, 18))

        divider = tk.Frame(container, bg="#E5E7EB", height=1)
        divider.pack(fill="x", pady=(0, 18))

        settings = tk.Frame(container, bg="#FFFFFF", padx=20, pady=16, highlightthickness=1, highlightbackground="#E5E7EB")
        settings.pack(fill="x", pady=10)
        ttk.Label(settings, text="Settings", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))

        self._input_row(settings)
        self._output_row(settings)
        self._worker_row(settings)

        actions = tk.Frame(container, bg="#F7F8FA")
        actions.pack(fill="x", pady=12)
        self.start_btn = tk.Button(
            actions,
            text="Start Parsing",
            command=self._on_start,
            bg="#2563EB",
            fg="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=24,
            pady=8,
            activebackground="#1D4ED8",
        )
        self.start_btn.pack(side="left")

        self.status_label = tk.Label(
            actions,
            text="Ready",
            bg="#F7F8FA",
            fg="#6B7280",
            font=("Segoe UI", 9),
        )
        self.status_label.pack(side="right")

        log_card = tk.Frame(container, bg="#FFFFFF", padx=20, pady=16, highlightthickness=1, highlightbackground="#E5E7EB")
        log_card.pack(fill="both", expand=True, pady=10)
        ttk.Label(log_card, text="Run Log", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))

        self.log_text = tk.Text(log_card, height=18, bg="#F9FAFB", fg="#111827", relief="flat")
        self.log_text.pack(fill="both", expand=True)

    def _input_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Input folder (lots)", style="Section.TLabel").pack(anchor="w")
        entry = tk.Entry(row, textvariable=self.input_dir_var, bg="#F9FAFB", relief="flat")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0))
        tk.Button(
            row,
            text="Browse",
            command=self._choose_input_dir,
            bg="#E5E7EB",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="right", pady=(6, 0))

    def _output_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Output folder", style="Section.TLabel").pack(anchor="w")
        entry = tk.Entry(row, textvariable=self.output_dir_var, bg="#F9FAFB", relief="flat")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0))
        tk.Button(
            row,
            text="Browse",
            command=self._choose_output_dir,
            bg="#E5E7EB",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="right", pady=(6, 0))

    def _worker_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Workers (zip parsing)", style="Section.TLabel").pack(anchor="w")
        spin = tk.Spinbox(row, from_=1, to=16, textvariable=self.max_workers_var, width=6)
        spin.pack(side="left", pady=(6, 0))

    def _choose_input_dir(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.input_dir_var.set(folder)

    def _choose_output_dir(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.output_dir_var.set(folder)

    def _log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{timestamp}] {message}\n")
        self.log_text.see("end")

    def _set_status(self, text: str) -> None:
        self.status_label.config(text=text)

    def _on_start(self) -> None:
        input_dir = self.input_dir_var.get().strip()
        output_dir = self.output_dir_var.get().strip()
        if not input_dir or not output_dir:
            messagebox.showerror("Missing Input", "Please select input and output folders.")
            return
        self.start_btn.config(state="disabled")
        self._set_status("Running...")
        self._log("Starting parsing job.")

        threading.Thread(
            target=self._run_parse,
            args=(Path(input_dir), Path(output_dir)),
            daemon=True,
        ).start()

    def _run_parse(self, input_dir: Path, output_dir: Path) -> None:
        try:
            if not list_lot_folders(input_dir):
                self.root.after(0, lambda: messagebox.showwarning("No Lots", "No lot folders found."))
                self.root.after(0, lambda: self.start_btn.config(state="normal"))
                self.root.after(0, lambda: self._set_status("Ready"))
                return

            parser = ContactLogParser(max_workers=int(self.max_workers_var.get()))

            def on_progress(message: str, idx: int, total: int) -> None:
                self.root.after(0, lambda m=message, i=idx, t=total: self._log(f"[{i}/{t}] {m}"))

            records = parser.parse_root_folder(input_dir, progress_callback=on_progress)
            if not records:
                self.root.after(0, lambda: messagebox.showwarning("No Data", "No records extracted."))
                self.root.after(0, lambda: self.start_btn.config(state="normal"))
                self.root.after(0, lambda: self._set_status("Ready"))
                return

            output_file = ContactLogParser.export_records(records, output_dir)
            self.root.after(0, lambda: self._log(f"Exported: {output_file}"))
            self.root.after(0, lambda: messagebox.showinfo("Done", f"Export saved to:\n{output_file}"))
        finally:
            self.root.after(0, lambda: self.start_btn.config(state="normal"))
            self.root.after(0, lambda: self._set_status("Ready"))

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    app = ContactParserGUI()
    app.run()


if __name__ == "__main__":
    main()
"""
Contact parser GUI
==================
GUI wrapper for contact_parser_core.
"""

from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from contact_parser_core import ContactLogParser, list_lot_folders


class ContactParserGUI:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("DLlog Contact Parser")
        self.root.geometry("980x720")
        self.root.configure(bg="#F7F8FA")

        self.input_dir_var = tk.StringVar()
        self.output_dir_var = tk.StringVar()
        self.max_workers_var = tk.IntVar(value=4)

        self._build_ui()

    def _build_ui(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#F7F8FA")
        style.configure("TLabel", background="#F7F8FA", foreground="#111827", font=("Segoe UI", 10))
        style.configure("Title.TLabel", background="#F7F8FA", foreground="#111827", font=("Segoe UI", 20, "bold"))
        style.configure("SubTitle.TLabel", background="#F7F8FA", foreground="#6B7280", font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background="#FFFFFF", foreground="#111827", font=("Segoe UI", 12, "bold"))
        style.configure("Section.TLabel", background="#FFFFFF", foreground="#6B7280", font=("Segoe UI", 9, "bold"))

        container = tk.Frame(self.root, bg="#F7F8FA", padx=28, pady=22)
        container.pack(fill="both", expand=True)

        title = ttk.Label(container, text="DLlog Contact Parser", style="Title.TLabel")
        title.pack(anchor="w")
        subtitle = ttk.Label(
            container,
            text="Parse contact logs from downloaded lots and export to Excel.",
            style="SubTitle.TLabel",
        )
        subtitle.pack(anchor="w", pady=(4, 18))

        divider = tk.Frame(container, bg="#E5E7EB", height=1)
        divider.pack(fill="x", pady=(0, 18))

        settings = tk.Frame(container, bg="#FFFFFF", padx=20, pady=16, highlightthickness=1, highlightbackground="#E5E7EB")
        settings.pack(fill="x", pady=10)
        ttk.Label(settings, text="Settings", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))

        self._input_row(settings)
        self._output_row(settings)
        self._worker_row(settings)

        actions = tk.Frame(container, bg="#F7F8FA")
        actions.pack(fill="x", pady=12)
        self.start_btn = tk.Button(
            actions,
            text="Start Parsing",
            command=self._on_start,
            bg="#2563EB",
            fg="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=24,
            pady=8,
            activebackground="#1D4ED8",
        )
        self.start_btn.pack(side="left")

        self.status_label = tk.Label(
            actions,
            text="Ready",
            bg="#F7F8FA",
            fg="#6B7280",
            font=("Segoe UI", 9),
        )
        self.status_label.pack(side="right")

        log_card = tk.Frame(container, bg="#FFFFFF", padx=20, pady=16, highlightthickness=1, highlightbackground="#E5E7EB")
        log_card.pack(fill="both", expand=True, pady=10)
        ttk.Label(log_card, text="Run Log", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))

        self.log_text = tk.Text(log_card, height=18, bg="#F9FAFB", fg="#111827", relief="flat")
        self.log_text.pack(fill="both", expand=True)

    def _input_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Input folder (lots)", style="Section.TLabel").pack(anchor="w")
        entry = tk.Entry(row, textvariable=self.input_dir_var, bg="#F9FAFB", relief="flat")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0))
        tk.Button(
            row,
            text="Browse",
            command=self._choose_input_dir,
            bg="#E5E7EB",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="right", pady=(6, 0))

    def _output_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Output folder", style="Section.TLabel").pack(anchor="w")
        entry = tk.Entry(row, textvariable=self.output_dir_var, bg="#F9FAFB", relief="flat")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0))
        tk.Button(
            row,
            text="Browse",
            command=self._choose_output_dir,
            bg="#E5E7EB",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="right", pady=(6, 0))

    def _worker_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Workers (zip parsing)", style="Section.TLabel").pack(anchor="w")
        spin = tk.Spinbox(row, from_=1, to=16, textvariable=self.max_workers_var, width=6)
        spin.pack(side="left", pady=(6, 0))

    def _choose_input_dir(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.input_dir_var.set(folder)

    def _choose_output_dir(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.output_dir_var.set(folder)

    def _log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{timestamp}] {message}\n")
        self.log_text.see("end")

    def _set_status(self, text: str) -> None:
        self.status_label.config(text=text)

    def _on_start(self) -> None:
        input_dir = self.input_dir_var.get().strip()
        output_dir = self.output_dir_var.get().strip()
        if not input_dir or not output_dir:
            messagebox.showerror("Missing Input", "Please select input and output folders.")
            return
        self.start_btn.config(state="disabled")
        self._set_status("Running...")
        self._log("Starting parsing job.")

        threading.Thread(
            target=self._run_parse,
            args=(Path(input_dir), Path(output_dir)),
            daemon=True,
        ).start()

    def _run_parse(self, input_dir: Path, output_dir: Path) -> None:
        try:
            if not list_lot_folders(input_dir):
                self.root.after(0, lambda: messagebox.showwarning("No Lots", "No lot folders found."))
                self.root.after(0, lambda: self.start_btn.config(state="normal"))
                self.root.after(0, lambda: self._set_status("Ready"))
                return

            parser = ContactLogParser(max_workers=int(self.max_workers_var.get()))

            def on_progress(message: str, idx: int, total: int) -> None:
                self.root.after(0, lambda m=message, i=idx, t=total: self._log(f"[{i}/{t}] {m}"))

            records = parser.parse_root_folder(input_dir, progress_callback=on_progress)
            if not records:
                self.root.after(0, lambda: messagebox.showwarning("No Data", "No records extracted."))
                self.root.after(0, lambda: self.start_btn.config(state="normal"))
                self.root.after(0, lambda: self._set_status("Ready"))
                return

            output_file = ContactLogParser.export_records(records, output_dir)
            self.root.after(0, lambda: self._log(f"Exported: {output_file}"))
            self.root.after(0, lambda: messagebox.showinfo("Done", f"Export saved to:\n{output_file}"))
        finally:
            self.root.after(0, lambda: self.start_btn.config(state="normal"))
            self.root.after(0, lambda: self._set_status("Ready"))

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    app = ContactParserGUI()
    app.run()


if __name__ == "__main__":
    main()
"""
Contact log parser subproject
=============================
Parse batch DL logs to extract tb_Contact parameters and export to Excel.
"""

from __future__ import annotations

import os
import re
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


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


def parse_txt_content(
    content: str,
    lot: str,
    test_round: str,
    site_number: str,
) -> List[UnitRecord]:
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
    """可复用的 Contact 日志解析器（供 GUI/下载主线复用）。"""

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


class ContactParserGUI:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("DLlog Contact Parser")
        self.root.geometry("980x720")
        self.root.configure(bg="#F7F8FA")

        self.input_dir_var = tk.StringVar()
        self.output_dir_var = tk.StringVar()
        self.max_workers_var = tk.IntVar(value=4)

        self._build_ui()

    def _build_ui(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#F7F8FA")
        style.configure("TLabel", background="#F7F8FA", foreground="#111827", font=("Segoe UI", 10))
        style.configure("Title.TLabel", background="#F7F8FA", foreground="#111827", font=("Segoe UI", 20, "bold"))
        style.configure("SubTitle.TLabel", background="#F7F8FA", foreground="#6B7280", font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background="#FFFFFF", foreground="#111827", font=("Segoe UI", 12, "bold"))
        style.configure("Section.TLabel", background="#FFFFFF", foreground="#6B7280", font=("Segoe UI", 9, "bold"))

        container = tk.Frame(self.root, bg="#F7F8FA", padx=28, pady=22)
        container.pack(fill="both", expand=True)

        title = ttk.Label(container, text="DLlog Contact Parser", style="Title.TLabel")
        title.pack(anchor="w")
        subtitle = ttk.Label(
            container,
            text="Parse contact logs from downloaded lots and export to Excel.",
            style="SubTitle.TLabel",
        )
        subtitle.pack(anchor="w", pady=(4, 18))

        divider = tk.Frame(container, bg="#E5E7EB", height=1)
        divider.pack(fill="x", pady=(0, 18))

        settings = tk.Frame(container, bg="#FFFFFF", padx=20, pady=16, highlightthickness=1, highlightbackground="#E5E7EB")
        settings.pack(fill="x", pady=10)
        ttk.Label(settings, text="Settings", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))

        self._input_row(settings)
        self._output_row(settings)
        self._worker_row(settings)

        actions = tk.Frame(container, bg="#F7F8FA")
        actions.pack(fill="x", pady=12)
        self.start_btn = tk.Button(
            actions,
            text="Start Parsing",
            command=self._on_start,
            bg="#2563EB",
            fg="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=24,
            pady=8,
            activebackground="#1D4ED8",
        )
        self.start_btn.pack(side="left")

        self.status_label = tk.Label(
            actions,
            text="Ready",
            bg="#F7F8FA",
            fg="#6B7280",
            font=("Segoe UI", 9),
        )
        self.status_label.pack(side="right")

        log_card = tk.Frame(container, bg="#FFFFFF", padx=20, pady=16, highlightthickness=1, highlightbackground="#E5E7EB")
        log_card.pack(fill="both", expand=True, pady=10)
        ttk.Label(log_card, text="Run Log", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))

        self.log_text = tk.Text(log_card, height=18, bg="#F9FAFB", fg="#111827", relief="flat")
        self.log_text.pack(fill="both", expand=True)

    def _input_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Input folder (lots)", style="Section.TLabel").pack(anchor="w")
        entry = tk.Entry(row, textvariable=self.input_dir_var, bg="#F9FAFB", relief="flat")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0))
        tk.Button(
            row,
            text="Browse",
            command=self._choose_input_dir,
            bg="#E5E7EB",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="right", pady=(6, 0))

    def _output_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Output folder", style="Section.TLabel").pack(anchor="w")
        entry = tk.Entry(row, textvariable=self.output_dir_var, bg="#F9FAFB", relief="flat")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0))
        tk.Button(
            row,
            text="Browse",
            command=self._choose_output_dir,
            bg="#E5E7EB",
            relief="flat",
            padx=12,
            pady=6,
        ).pack(side="right", pady=(6, 0))

    def _worker_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Workers (zip parsing)", style="Section.TLabel").pack(anchor="w")
        spin = tk.Spinbox(row, from_=1, to=16, textvariable=self.max_workers_var, width=6)
        spin.pack(side="left", pady=(6, 0))

    def _choose_input_dir(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.input_dir_var.set(folder)

    def _choose_output_dir(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.output_dir_var.set(folder)

    def _log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{timestamp}] {message}\n")
        self.log_text.see("end")

    def _set_status(self, text: str) -> None:
        self.status_label.config(text=text)

    def _on_start(self) -> None:
        input_dir = self.input_dir_var.get().strip()
        output_dir = self.output_dir_var.get().strip()
        if not input_dir or not output_dir:
            messagebox.showerror("Missing Input", "Please select input and output folders.")
            return
        self.start_btn.config(state="disabled")
        self._set_status("Running...")
        self._log("Starting parsing job.")

        threading.Thread(
            target=self._run_parse,
            args=(Path(input_dir), Path(output_dir)),
            daemon=True,
        ).start()

    def _run_parse(self, input_dir: Path, output_dir: Path) -> None:
        try:
            lot_folders = list_lot_folders(input_dir)
            if not lot_folders:
                self.root.after(0, lambda: messagebox.showwarning("No Lots", "No lot folders found."))
                self.root.after(0, lambda: self.start_btn.config(state="normal"))
                self.root.after(0, lambda: self._set_status("Ready"))
                return

            self._log(f"Found {len(lot_folders)} lot folders.")
            parser = ContactLogParser(max_workers=int(self.max_workers_var.get()))

            def on_progress(message: str, idx: int, total: int) -> None:
                self.root.after(0, lambda m=message, i=idx, t=total: self._log(f"[{i}/{t}] {m}"))

            records = parser.parse_root_folder(input_dir, progress_callback=on_progress)

            if not records:
                self.root.after(0, lambda: messagebox.showwarning("No Data", "No records extracted."))
                self.root.after(0, lambda: self.start_btn.config(state="normal"))
                self.root.after(0, lambda: self._set_status("Ready"))
                return

            output_file = ContactLogParser.export_records(records, output_dir)

            self.root.after(0, lambda: self._log(f"Exported: {output_file}"))
            self.root.after(0, lambda: messagebox.showinfo("Done", f"Export saved to:\n{output_file}"))
        finally:
            self.root.after(0, lambda: self.start_btn.config(state="normal"))
            self.root.after(0, lambda: self._set_status("Ready"))

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    app = ContactParserGUI()
    app.run()


if __name__ == "__main__":
    main()
