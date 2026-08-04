"""
ICC / ICCQ Distribution Plotter
Reads Book2.xlsx (or given xlsx) and saves PNG charts.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import norm

# Default configs matching original ICC.py / ICCQ2.py
PLOTS = [
    {
        "column": 0,
        "name": "ICC",
        "title": "ICC Distribution",
        "xlabel": "ICC",
        "usl": 950,
        "lsl": -950,
        "output": "ICC Distribution.png",
    },
    {
        "column": 1,
        "name": "ICCQ",
        "title": "ICCQ Distribution",
        "xlabel": "ICC",
        "usl": 1200,
        "lsl": -1200,
        "output": "ICCQ Distribution.png",
    },
]


def load_column(df: pd.DataFrame, column: int) -> pd.Series:
    if column >= df.shape[1]:
        raise ValueError(
            f"Column index {column} out of range (file has {df.shape[1]} columns)"
        )
    data = pd.to_numeric(df.iloc[:, column], errors="coerce").dropna()
    if data.empty:
        raise ValueError(f"No numeric data in column {column}")
    return data


def compute_stats(data: pd.Series, usl: float, lsl: float) -> dict:
    mean = float(data.mean())
    sigma = float(data.std(ddof=1))
    if sigma == 0:
        raise ValueError("Std Dev is 0; cannot compute capability")
    cpu = (usl - mean) / (3 * sigma)
    cpl = (mean - lsl) / (3 * sigma)
    return {
        "N": len(data),
        "Max_Value": float(data.max()),
        "Min_Value": float(data.min()),
        "Mean": mean,
        "Sigma": sigma,
        "Cpu": cpu,
        "Cpl": cpl,
        "Cpk": min(cpu, cpl),
        "USL": usl,
        "LSL": lsl,
    }


def plot_distribution(
    data: pd.Series,
    stats: dict,
    *,
    title: str,
    xlabel: str,
    output_path: Path,
) -> None:
    usl = stats["USL"]
    lsl = stats["LSL"]
    mean = stats["Mean"]
    sigma = stats["Sigma"]

    margin = (usl - lsl) * 0.08
    x_min = lsl - margin
    x_max = usl + margin
    x = np.linspace(x_min, x_max, 2000)
    y = norm.pdf(x, mean, sigma)

    fig, ax = plt.subplots(figsize=(10, 6), dpi=150)

    ax.plot(
        x,
        y,
        color="blue",
        linewidth=2,
        label=f"Normal Distribution (μ={mean:.2f}, σ={sigma:.2f})",
    )
    ax.fill_between(x, y, color="blue", alpha=0.18)

    ax.axvline(lsl, color="red", linestyle="--", linewidth=1.8, label=f"LSL ({lsl})")
    ax.axvline(usl, color="red", linestyle="--", linewidth=1.8, label=f"USL ({usl})")

    info = (
        f"Max Value = {stats['Max_Value']:.3f}\n"
        f"Min Value = {stats['Min_Value']:.3f}\n"
        f"Average = {stats['Mean']:.3f}\n"
        f"Std Dev = {stats['Sigma']:.3f}\n"
        f"USL = {usl}\n"
        f"LSL = {lsl}\n"
        f"Cpu = {stats['Cpu']:.3f}\n"
        f"Cpl = {stats['Cpl']:.3f}\n"
        f"Cpk = {stats['Cpk']:.3f}\n"
        f"N = {stats['N']}"
    )
    ax.text(
        0.03,
        0.96,
        info,
        transform=ax.transAxes,
        fontsize=9,
        color="gray",
        alpha=0.55,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="white", edgecolor="gray", alpha=0.25),
    )

    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlim(x_min, x_max)
    ax.set_xlabel(xlabel, fontsize=11)

    y_bottom, y_top = ax.get_ylim()
    label_y = y_bottom - (y_top - y_bottom) * 0.08
    ax.text(lsl, label_y, f"{lsl}", color="red", fontsize=12, ha="center")
    ax.text(usl, label_y, f"{usl}", color="red", fontsize=12, ha="center")

    plt.subplots_adjust(bottom=0.18)
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.legend(loc="upper right", framealpha=0.9)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def print_stats(name: str, stats: dict) -> None:
    print("=" * 30)
    print(f"{name} Distribution")
    print("=" * 30)
    print(f"N       = {stats['N']}")
    print(f"Max     = {stats['Max_Value']:.4f}")
    print(f"Min     = {stats['Min_Value']:.4f}")
    print(f"Mean    = {stats['Mean']:.4f}")
    print(f"Sigma   = {stats['Sigma']:.4f}")
    print(f"Cpu     = {stats['Cpu']:.4f}")
    print(f"Cpl     = {stats['Cpl']:.4f}")
    print(f"Cpk     = {stats['Cpk']:.4f}")
    print()


def run(input_file: Path, output_dir: Path) -> list[Path]:
    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    df = pd.read_excel(input_file)
    saved: list[Path] = []

    for cfg in PLOTS:
        data = load_column(df, cfg["column"])
        stats = compute_stats(data, cfg["usl"], cfg["lsl"])
        out = output_dir / cfg["output"]
        plot_distribution(
            data,
            stats,
            title=cfg["title"],
            xlabel=cfg["xlabel"],
            output_path=out,
        )
        print_stats(cfg["name"], stats)
        print(f"Saved: {out.resolve()}")
        saved.append(out)

    return saved


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Generate ICC / ICCQ distribution PNG charts from Excel."
    )
    parser.add_argument(
        "input_file",
        nargs="?",
        default=str(here / "Book2.xlsx"),
        help="Excel file path (default: Book2.xlsx next to this script)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        default=str(here),
        help="Directory for PNG output (default: script directory)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        run(Path(args.input_file), Path(args.output_dir))
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
