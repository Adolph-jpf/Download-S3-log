"""
ICC / ICCQ Distribution Plotter
Reads an xlsx and saves PNG charts with LSL/USL lines.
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

# Per-dataset plot definitions: column, limits, output name.
DATASET_PLOTS: dict[str, list[dict]] = {
    "111111": [
        {
            "column": 1,
            "name": "ICCQ",
            "title": "ICCQ Distribution",
            "xlabel": "ICCQ",
            "lsl": 3.75,
            "usl": 195.0,
            "output_suffix": "ICCQ_LSL3.75_USL195.png",
        },
        {
            "column": 0,
            "name": "ICC",
            "title": "ICC Distribution",
            "xlabel": "ICC",
            "lsl": 2.5,
            "usl": 188.0,
            "output_suffix": "ICC_LSL2.5_USL188.png",
        },
        {
            "column": 0,
            "name": "ICC",
            "title": "ICC Distribution",
            "xlabel": "ICC",
            "lsl": 2.5,
            "usl": 187.5,
            "output_suffix": "ICC_LSL2.5_USL187.5.png",
        },
    ],
    "2222qw2": [
        {
            "column": 0,
            "name": "ICC",
            "title": "ICC Distribution",
            "xlabel": "ICC",
            "lsl": 2.5,
            "usl": 146.0,
            "output_suffix": "ICC_LSL2.5_USL146.png",
        },
        {
            "column": 1,
            "name": "ICCQ",
            "title": "ICCQ Distribution",
            "xlabel": "ICCQ",
            "lsl": 3.75,
            "usl": 175.0,
            "output_suffix": "ICCQ_Distribution.png",
        },
    ],
}

DEFAULT_PLOTS = [
    {
        "column": 0,
        "name": "ICC",
        "title": "ICC Distribution",
        "xlabel": "ICC",
        "lsl": 2.5,
        "usl": 146.5,
        "output_suffix": "ICC_Distribution.png",
    },
    {
        "column": 1,
        "name": "ICCQ",
        "title": "ICCQ Distribution",
        "xlabel": "ICCQ",
        "lsl": 3.75,
        "usl": 175.0,
        "output_suffix": "ICCQ_Distribution.png",
    },
]


def plots_for(stem: str) -> list[dict]:
    return DATASET_PLOTS.get(stem, DEFAULT_PLOTS)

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


def plot_xlim(stats: dict) -> tuple[float, float]:
    """Include data + LSL/USL, with extra padding so lines are not flush with frame."""
    usl = stats["USL"]
    lsl = stats["LSL"]
    mean = stats["Mean"]
    sigma = stats["Sigma"]
    left = min(lsl, stats["Min_Value"], mean - 4 * sigma)
    right = max(usl, stats["Max_Value"], mean + 4 * sigma)
    span = max(right - left, 1.0)
    pad = span * 0.12
    return left - pad, right + pad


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

    x_min, x_max = plot_xlim(stats)
    x = np.linspace(x_min, x_max, 2000)
    y = norm.pdf(x, mean, sigma)

    fig, ax = plt.subplots(figsize=(10, 6), dpi=150)

    ax.hist(
        data,
        bins=min(60, max(20, int(np.sqrt(len(data))))),
        density=True,
        color="steelblue",
        alpha=0.35,
        edgecolor="white",
        linewidth=0.4,
        label="Data histogram",
    )

    ax.plot(
        x,
        y,
        color="blue",
        linewidth=2,
        label=f"Normal Distribution (μ={mean:.2f}, σ={sigma:.2f})",
    )
    ax.fill_between(x, y, color="blue", alpha=0.12)

    # Spec lines: thick, high z-order, clearly inset from axes frame
    ax.axvline(
        lsl,
        color="#E10600",
        linestyle="--",
        linewidth=3.0,
        zorder=5,
        label=f"LSL ({lsl})",
    )
    ax.axvline(
        usl,
        color="#E10600",
        linestyle="--",
        linewidth=3.0,
        zorder=5,
        label=f"USL ({usl})",
    )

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
        alpha=0.75,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="white", edgecolor="gray", alpha=0.35),
    )

    ax.set_xlim(x_min, x_max)
    ax.set_xlabel(xlabel, fontsize=11)
    ax.set_ylabel("Density", fontsize=11)
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.legend(loc="upper right", framealpha=0.9)
    ax.grid(True, alpha=0.25)

    # Labels on the lines themselves (top + bottom) so they cannot be missed
    y_bottom, y_top = ax.get_ylim()
    ax.set_ylim(y_bottom, y_top * 1.08)
    y_bottom, y_top = ax.get_ylim()
    top_y = y_top * 0.92
    bottom_y = y_bottom + (y_top - y_bottom) * 0.03
    for xpos, name in ((lsl, f"LSL\n{lsl}"), (usl, f"USL\n{usl}")):
        ax.text(
            xpos,
            top_y,
            name,
            color="#E10600",
            fontsize=11,
            fontweight="bold",
            ha="center",
            va="top",
            zorder=6,
            bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#E10600", alpha=0.9),
        )
        ax.text(
            xpos,
            bottom_y,
            f"{xpos}",
            color="#E10600",
            fontsize=11,
            fontweight="bold",
            ha="center",
            va="bottom",
            zorder=6,
        )

    plt.subplots_adjust(bottom=0.14)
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
    print(f"LSL     = {stats['LSL']}")
    print(f"USL     = {stats['USL']}")
    print(f"Cpu     = {stats['Cpu']:.4f}")
    print(f"Cpl     = {stats['Cpl']:.4f}")
    print(f"Cpk     = {stats['Cpk']:.4f}")
    print()


def run(input_file: Path, output_dir: Path) -> list[Path]:
    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    df = pd.read_excel(input_file)
    stem = input_file.stem
    saved: list[Path] = []

    for cfg in plots_for(stem):
        lsl = float(cfg["lsl"])
        usl = float(cfg["usl"])
        data = load_column(df, cfg["column"])
        stats = compute_stats(data, usl, lsl)
        out = output_dir / f"{stem}_{cfg['output_suffix']}"
        plot_distribution(
            data,
            stats,
            title=f"{cfg['title']} ({stem})  LSL={lsl} USL={usl}",
            xlabel=cfg["xlabel"],
            output_path=out,
        )
        print_stats(f"{cfg['name']} LSL={lsl} USL={usl}", stats)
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
