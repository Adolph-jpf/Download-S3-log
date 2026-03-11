"""
Download + Contact item entrypoint.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import S3_Download_optimized as app


def main() -> None:
    app.create_gui()
    app.root.mainloop()


if __name__ == "__main__":
    main()
