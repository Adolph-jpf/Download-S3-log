"""Basic tests for icc_plot."""

from pathlib import Path

import pandas as pd
import pytest

from icc_plot import compute_stats, load_column, run


def test_load_column_and_stats():
    df = pd.DataFrame({"ICC": [10.0, 20.0, 30.0], "ICCQ": [100.0, 200.0, 300.0]})
    data = load_column(df, 0)
    assert len(data) == 3
    stats = compute_stats(data, usl=950, lsl=-950)
    assert stats["N"] == 3
    assert stats["Mean"] == pytest.approx(20.0)
    assert stats["Cpk"] > 0


def test_run_generates_pngs(tmp_path: Path):
    xlsx = tmp_path / "sample.xlsx"
    pd.DataFrame(
        {
            "ICC": [29.7, 28.8, 30.3, 30.2, 29.9],
            "ICCQ": [718, 571, 569, 587, 600],
        }
    ).to_excel(xlsx, index=False)

    out_dir = tmp_path / "out"
    saved = run(xlsx, out_dir)
    assert len(saved) == 2
    assert saved[0].name == "sample_ICC_Distribution.png"
    assert saved[1].name == "sample_ICCQ_Distribution.png"
    for p in saved:
        assert p.exists()
        assert p.stat().st_size > 1000
