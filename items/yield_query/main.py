"""
Yield query item entrypoint.
"""

from __future__ import annotations

import sys
from pathlib import Path
import tkinter as tk

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from main_gui import SmartEngineerApp


def main() -> None:
    root = tk.Tk()
    app = SmartEngineerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
