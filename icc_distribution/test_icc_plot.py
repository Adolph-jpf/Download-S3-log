"""Basic tests for icc_plot."""

from pathlib import Path

import pandas as pd
import pytest

from icc_plot import compute_stats, load_column, plots_for, run


def test_plots_for_111111():
    plots = plots_for("111111")
    assert len(plots) == 3
    assert plots[0]["name"] == "ICCQ"
    assert plots[0]["usl"] == 195.0
    assert plots[1]["usl"] == 188.0
    assert plots[2]["usl"] == 187.5


def test_load_column_and_stats():
    df = pd.DataFrame({"ICC": [10.0, 20.0, 30.0], "ICCQ": [100.0, 200.0, 300.0]})
    data = load_column(df, 0)
    assert len(data) == 3
    stats = compute_stats(data, usl=188.0, lsl=2.5)
    assert stats["N"] == 3
    assert stats["Mean"] == pytest.approx(20.0)
    assert stats["Cpk"] > 0


def test_run_generates_three_pngs_for_111111(tmp_path: Path):
    xlsx = tmp_path / "111111.xlsx"
    pd.DataFrame(
        {
            "ICC": [29.7, 28.8, 30.3, 30.2, 29.9],
            "ICCQ": [100, 110, 105, 108, 112],
        }
    ).to_excel(xlsx, index=False)

    out_dir = tmp_path / "out"
    saved = run(xlsx, out_dir)
    assert len(saved) == 3
    assert saved[0].name == "111111_ICCQ_LSL3.75_USL195.png"
    assert saved[1].name == "111111_ICC_LSL2.5_USL188.png"
    assert saved[2].name == "111111_ICC_LSL2.5_USL187.5.png"
    for p in saved:
        assert p.exists()
        assert p.stat().st_size > 1000
