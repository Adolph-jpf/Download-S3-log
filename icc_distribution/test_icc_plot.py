"""Basic tests for icc_plot."""

from pathlib import Path

import pandas as pd
import pytest

from icc_plot import compute_stats, load_column, resolve_limits, run


def test_resolve_limits():
    assert resolve_limits("2222qw2", "ICC") == (2.5, 146.5)
    assert resolve_limits("111111", "ICC") == (2.5, 188.0)
    assert resolve_limits("2222qw2", "ICCQ") == (3.75, 175.0)
    assert resolve_limits("111111", "ICCQ") == (3.75, 175.0)


def test_load_column_and_stats():
    df = pd.DataFrame({"ICC": [10.0, 20.0, 30.0], "ICCQ": [100.0, 200.0, 300.0]})
    data = load_column(df, 0)
    assert len(data) == 3
    stats = compute_stats(data, usl=146.5, lsl=2.5)
    assert stats["N"] == 3
    assert stats["Mean"] == pytest.approx(20.0)
    assert stats["Cpk"] > 0


def test_run_generates_pngs(tmp_path: Path):
    xlsx = tmp_path / "2222qw2.xlsx"
    pd.DataFrame(
        {
            "ICC": [29.7, 28.8, 30.3, 30.2, 29.9],
            "ICCQ": [100, 110, 105, 108, 112],
        }
    ).to_excel(xlsx, index=False)

    out_dir = tmp_path / "out"
    saved = run(xlsx, out_dir)
    assert len(saved) == 2
    assert saved[0].name == "2222qw2_ICC_Distribution.png"
    assert saved[1].name == "2222qw2_ICCQ_Distribution.png"
    for p in saved:
        assert p.exists()
        assert p.stat().st_size > 1000
