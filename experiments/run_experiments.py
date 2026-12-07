#!/usr/bin/env python3
"""Run all CSP configurations on the puzzle catalog and export results + figures."""

from __future__ import annotations

import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from akari.board import Board
from akari.puzzles import generate_catalog, load_all_puzzles
from akari.solvers import SOLVER_CONFIGS, solve

RESULTS_DIR = ROOT / "results"
FIG_DIR = ROOT / "report" / "figures"
METHODS = list(SOLVER_CONFIGS.keys())


def ensure_puzzles(min_count: int = 30) -> list:
    puzzles = load_all_puzzles()
    if len(puzzles) < min_count:
        print(f"Catalog has {len(puzzles)} puzzles; generating...")
        generate_catalog()
        puzzles = load_all_puzzles()
    print(f"Loaded {len(puzzles)} puzzles")
    return puzzles


def run_one(board: Board, method: str, repeats: int = 1) -> dict:
    runs = []
    for _ in range(repeats):
        stats = solve(board, method=method, time_limit_s=20.0, node_limit=1_500_000)
        # Validate solution if claimed
        valid = False
        if stats.success:
            sol = board.copy()
            sol.bulbs = set(stats.solution_bulbs)
            valid = sol.is_valid_solution()
        runs.append(
            {
                "success": bool(stats.success and valid),
                "runtime_ms": stats.runtime_ms,
                "nodes": stats.nodes,
                "backtracks": stats.backtracks,
                "message": stats.message if (stats.success and valid) or not stats.success else "invalid_solution",
            }
        )
    # Aggregate: take median runtime / corresponding first successful or median
    runtimes = [r["runtime_ms"] for r in runs]
    best = runs[0]
    return {
        "success": best["success"],
        "runtime_ms": statistics.median(runtimes),
        "nodes": best["nodes"],
        "backtracks": best["backtracks"],
        "message": best["message"],
        "bulb_count": len(solve(board, method=method).solution_bulbs) if best["success"] else 0,
    }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    puzzles = ensure_puzzles(30)
    rows = []
    for i, p in enumerate(puzzles, 1):
        print(f"[{i}/{len(puzzles)}] {p['id']} ({p['size']}, {p['difficulty']})")
        for method in METHODS:
            res = run_one(p["board"], method)
            rows.append(
                {
                    "puzzle_id": p["id"],
                    "name": p["name"],
                    "size": p["size"],
                    "rows": p["board"].rows,
                    "cols": p["board"].cols,
                    "n_white": len(p["board"].white_cells()),
                    "difficulty": p["difficulty"],
                    "method": method,
                    "method_label": SOLVER_CONFIGS[method].label,
                    **res,
                }
            )
            status = "OK" if res["success"] else "FAIL"
            print(
                f"  {method:7s} {status:4s}  "
                f"{res['runtime_ms']:8.2f} ms  "
                f"nodes={res['nodes']:<8d} backtracks={res['backtracks']}"
            )

    # Write CSV + JSON
    csv_path = RESULTS_DIR / "experiment_results.csv"
    fieldnames = list(rows[0].keys())
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    json_path = RESULTS_DIR / "experiment_results.json"
    json_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    summary = build_summary(rows)
    (RESULTS_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_summary_markdown(summary, RESULTS_DIR / "summary.md")
    make_figures(rows, summary)
    print(f"\nWrote {csv_path}")
    print(f"Wrote figures to {FIG_DIR}")


def build_summary(rows: list) -> dict:
    by_method = defaultdict(list)
    for r in rows:
        by_method[r["method"]].append(r)

    method_stats = {}
    for method, items in by_method.items():
        succ = [x for x in items if x["success"]]
        method_stats[method] = {
            "label": SOLVER_CONFIGS[method].label,
            "n": len(items),
            "success_count": len(succ),
            "success_rate": 100.0 * len(succ) / len(items) if items else 0.0,
            "avg_runtime_ms": statistics.mean(x["runtime_ms"] for x in succ) if succ else None,
            "median_runtime_ms": statistics.median(x["runtime_ms"] for x in succ) if succ else None,
            "avg_nodes": statistics.mean(x["nodes"] for x in succ) if succ else None,
            "median_nodes": statistics.median(x["nodes"] for x in succ) if succ else None,
            "avg_backtracks": statistics.mean(x["backtracks"] for x in succ) if succ else None,
            "median_backtracks": statistics.median(x["backtracks"] for x in succ) if succ else None,
            "min_runtime_ms": min((x["runtime_ms"] for x in succ), default=None),
            "max_runtime_ms": max((x["runtime_ms"] for x in succ), default=None),
        }

    # Difficulty breakdown
    by_diff = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by_diff[r["difficulty"]][r["method"]].append(r)

    difficulty = {}
    for diff, methods in by_diff.items():
        difficulty[diff] = {}
        for method, items in methods.items():
            succ = [x for x in items if x["success"]]
            difficulty[diff][method] = {
                "n": len(items),
                "success_rate": 100.0 * len(succ) / len(items) if items else 0,
                "avg_runtime_ms": statistics.mean(x["runtime_ms"] for x in succ) if succ else None,
                "avg_nodes": statistics.mean(x["nodes"] for x in succ) if succ else None,
                "avg_backtracks": statistics.mean(x["backtracks"] for x in succ) if succ else None,
            }

    # Size groups
    by_size = defaultdict(lambda: defaultdict(list))
    for r in rows:
        key = f"{r['rows']}x{r['cols']}"
        by_size[key][r["method"]].append(r)
    size = {}
    for sz, methods in by_size.items():
        size[sz] = {}
        for method, items in methods.items():
            succ = [x for x in items if x["success"]]
            size[sz][method] = {
                "n": len(items),
                "avg_runtime_ms": statistics.mean(x["runtime_ms"] for x in succ) if succ else None,
                "avg_nodes": statistics.mean(x["nodes"] for x in succ) if succ else None,
                "avg_backtracks": statistics.mean(x["backtracks"] for x in succ) if succ else None,
            }

    return {
        "n_puzzles": len({r["puzzle_id"] for r in rows}),
        "n_runs": len(rows),
        "methods": method_stats,
        "by_difficulty": difficulty,
        "by_size": size,
    }


def write_summary_markdown(summary: dict, path: Path) -> None:
    lines = ["# Experiment Summary", ""]
    lines.append(f"- Puzzles: **{summary['n_puzzles']}**")
    lines.append(f"- Total solver runs: **{summary['n_runs']}**")
    lines.append("")
    lines.append("| Method | Success % | Median runtime (ms) | Median nodes | Median backtracks |")
    lines.append("|---|---:|---:|---:|---:|")
    for method, s in summary["methods"].items():
        lines.append(
            f"| {s['label']} | {s['success_rate']:.1f} | "
            f"{_fmt(s['median_runtime_ms'])} | {_fmt(s['median_nodes'])} | "
            f"{_fmt(s['median_backtracks'])} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _fmt(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def make_figures(rows: list, summary: dict) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        print("matplotlib not installed; skipping figures")
        return

    # Style
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.titlesize": 13,
            "axes.labelsize": 11,
            "figure.facecolor": "white",
            "axes.facecolor": "#fafafa",
            "axes.grid": True,
            "grid.alpha": 0.25,
        }
    )
    colors = {
        "bt": "#4C566A",
        "mrv": "#5E81AC",
        "fc": "#A3BE8C",
        "mrv_fc": "#BF616A",
    }
    labels = {m: SOLVER_CONFIGS[m].label for m in METHODS}
    short = {
        "bt": "BT",
        "mrv": "MRV",
        "fc": "FC",
        "mrv_fc": "MRV+FC",
    }

    # 1) Median runtime by method
    fig, ax = plt.subplots(figsize=(8, 4.5))
    vals = [summary["methods"][m]["median_runtime_ms"] or 0 for m in METHODS]
    bars = ax.bar([short[m] for m in METHODS], vals, color=[colors[m] for m in METHODS], edgecolor="white")
    ax.set_ylabel("Median runtime (ms)")
    ax.set_title("Median Solving Time by CSP Configuration")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:.1f}", ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "median_runtime.png", dpi=160)
    plt.close(fig)

    # 2) Median nodes
    fig, ax = plt.subplots(figsize=(8, 4.5))
    vals = [summary["methods"][m]["median_nodes"] or 0 for m in METHODS]
    bars = ax.bar([short[m] for m in METHODS], vals, color=[colors[m] for m in METHODS], edgecolor="white")
    ax.set_ylabel("Median search nodes")
    ax.set_title("Median Search Nodes Explored")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{int(v)}", ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "median_nodes.png", dpi=160)
    plt.close(fig)

    # 3) Median backtracks
    fig, ax = plt.subplots(figsize=(8, 4.5))
    vals = [summary["methods"][m]["median_backtracks"] or 0 for m in METHODS]
    bars = ax.bar([short[m] for m in METHODS], vals, color=[colors[m] for m in METHODS], edgecolor="white")
    ax.set_ylabel("Median backtracks")
    ax.set_title("Median Backtracks by Configuration")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{int(v)}", ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "median_backtracks.png", dpi=160)
    plt.close(fig)

    # 4) Success rate
    fig, ax = plt.subplots(figsize=(8, 4.5))
    vals = [summary["methods"][m]["success_rate"] for m in METHODS]
    bars = ax.bar([short[m] for m in METHODS], vals, color=[colors[m] for m in METHODS], edgecolor="white")
    ax.set_ylim(0, 110)
    ax.set_ylabel("Success rate (%)")
    ax.set_title("Solution Success Rate")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:.0f}%", ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "success_rate.png", dpi=160)
    plt.close(fig)

    # 5) Runtime by difficulty (grouped bars)
    diffs = sorted(summary["by_difficulty"].keys(), key=lambda d: {"easy": 0, "medium": 1, "hard": 2}.get(d, 3))
    x = np.arange(len(diffs))
    width = 0.18
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, m in enumerate(METHODS):
        vals = []
        for d in diffs:
            v = summary["by_difficulty"][d][m]["avg_runtime_ms"]
            vals.append(v if v is not None else 0)
        ax.bar(x + i * width, vals, width, label=short[m], color=colors[m])
    ax.set_xticks(x + 1.5 * width)
    ax.set_xticklabels([d.title() for d in diffs])
    ax.set_ylabel("Average runtime (ms)")
    ax.set_title("Average Runtime by Difficulty")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "runtime_by_difficulty.png", dpi=160)
    plt.close(fig)

    # 6) Nodes by difficulty
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, m in enumerate(METHODS):
        vals = []
        for d in diffs:
            v = summary["by_difficulty"][d][m]["avg_nodes"]
            vals.append(v if v is not None else 0)
        ax.bar(x + i * width, vals, width, label=short[m], color=colors[m])
    ax.set_xticks(x + 1.5 * width)
    ax.set_xticklabels([d.title() for d in diffs])
    ax.set_ylabel("Average search nodes")
    ax.set_title("Average Search Nodes by Difficulty")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "nodes_by_difficulty.png", dpi=160)
    plt.close(fig)

    # 7) Scatter: nodes vs runtime for each method (successful only)
    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    for m in METHODS:
        xs = [r["nodes"] for r in rows if r["method"] == m and r["success"]]
        ys = [r["runtime_ms"] for r in rows if r["method"] == m and r["success"]]
        ax.scatter(xs, ys, s=36, alpha=0.75, label=short[m], color=colors[m], edgecolors="white", linewidths=0.4)
    ax.set_xlabel("Search nodes")
    ax.set_ylabel("Runtime (ms)")
    ax.set_title("Runtime vs Search Nodes (successful runs)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "runtime_vs_nodes.png", dpi=160)
    plt.close(fig)

    # 8) Average backtracks by size (line chart for largest sizes present)
    sizes = sorted(summary["by_size"].keys(), key=lambda s: int(s.split("x")[0]) * int(s.split("x")[1]))
    fig, ax = plt.subplots(figsize=(9, 5))
    for m in METHODS:
        ys = []
        for sz in sizes:
            v = summary["by_size"][sz][m]["avg_backtracks"]
            ys.append(v if v is not None else float("nan"))
        ax.plot(sizes, ys, marker="o", label=short[m], color=colors[m], linewidth=2)
    ax.set_xlabel("Board size")
    ax.set_ylabel("Average backtracks")
    ax.set_title("Backtracks vs Board Size")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "backtracks_by_size.png", dpi=160)
    plt.close(fig)

    # 9) Combined dashboard-style figure for report cover feel
    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    fig.suptitle("Light Up (Akari) CSP Solver Comparison", fontsize=14, fontweight="bold")

    vals = [summary["methods"][m]["median_runtime_ms"] or 0 for m in METHODS]
    axes[0, 0].bar([short[m] for m in METHODS], vals, color=[colors[m] for m in METHODS])
    axes[0, 0].set_title("Median runtime (ms)")

    vals = [summary["methods"][m]["median_nodes"] or 0 for m in METHODS]
    axes[0, 1].bar([short[m] for m in METHODS], vals, color=[colors[m] for m in METHODS])
    axes[0, 1].set_title("Median nodes")

    vals = [summary["methods"][m]["median_backtracks"] or 0 for m in METHODS]
    axes[1, 0].bar([short[m] for m in METHODS], vals, color=[colors[m] for m in METHODS])
    axes[1, 0].set_title("Median backtracks")

    vals = [summary["methods"][m]["success_rate"] for m in METHODS]
    axes[1, 1].bar([short[m] for m in METHODS], vals, color=[colors[m] for m in METHODS])
    axes[1, 1].set_ylim(0, 110)
    axes[1, 1].set_title("Success rate (%)")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "dashboard.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
