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

        ttk.Label(container, text="DLlog Contact Parser", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            container,
            text="Parse contact logs from downloaded lots and export to Excel.",
            style="SubTitle.TLabel",
        ).pack(anchor="w", pady=(4, 18))

        tk.Frame(container, bg="#E5E7EB", height=1).pack(fill="x", pady=(0, 18))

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
        self.status_label = tk.Label(actions, text="Ready", bg="#F7F8FA", fg="#6B7280", font=("Segoe UI", 9))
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
        tk.Entry(row, textvariable=self.input_dir_var, bg="#F9FAFB", relief="flat").pack(
            side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0)
        )
        tk.Button(row, text="Browse", command=self._choose_input_dir, bg="#E5E7EB", relief="flat", padx=12, pady=6).pack(
            side="right", pady=(6, 0)
        )

    def _output_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Output folder", style="Section.TLabel").pack(anchor="w")
        tk.Entry(row, textvariable=self.output_dir_var, bg="#F9FAFB", relief="flat").pack(
            side="left", fill="x", expand=True, padx=(0, 8), pady=(6, 0)
        )
        tk.Button(row, text="Browse", command=self._choose_output_dir, bg="#E5E7EB", relief="flat", padx=12, pady=6).pack(
            side="right", pady=(6, 0)
        )

    def _worker_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg="#FFFFFF")
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="Workers (zip parsing)", style="Section.TLabel").pack(anchor="w")
        tk.Spinbox(row, from_=1, to=16, textvariable=self.max_workers_var, width=6).pack(side="left", pady=(6, 0))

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
        threading.Thread(target=self._run_parse, args=(Path(input_dir), Path(output_dir)), daemon=True).start()

    def _run_parse(self, input_dir: Path, output_dir: Path) -> None:
        try:
            if not list_lot_folders(input_dir):
                self.root.after(0, lambda: messagebox.showwarning("No Lots", "No lot folders found."))
                return

            parser = ContactLogParser(max_workers=int(self.max_workers_var.get()))

            def on_progress(message: str, idx: int, total: int) -> None:
                self.root.after(0, lambda m=message, i=idx, t=total: self._log(f"[{i}/{t}] {m}"))

            records = parser.parse_root_folder(input_dir, progress_callback=on_progress)
            if not records:
                self.root.after(0, lambda: messagebox.showwarning("No Data", "No records extracted."))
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
