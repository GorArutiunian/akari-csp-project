#!/usr/bin/env python3
"""Flask app for the Akari demo."""

from __future__ import annotations

import json
import os
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from flask import Flask, jsonify, render_template, request, send_from_directory

from akari.board import Board, Cell
from akari.puzzles import generate_catalog, load_all_puzzles, list_puzzles
from akari.solvers import SOLVER_CONFIGS, solve

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0  # always serve fresh UI assets
RESULTS_DIR = ROOT / "results"
METHODS = list(SOLVER_CONFIGS.keys())
SHORT = {"bt": "BT", "mrv": "MRV", "fc": "FC", "mrv_fc": "MRV+FC"}


@app.after_request
def _no_cache(resp):
    if request.path.startswith("/static/") or request.path == "/":
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return resp


def ensure_catalog():
    if len(list_puzzles()) < 30:
        generate_catalog()


def board_payload(board: Board) -> dict:
    cells = []
    for r in range(board.rows):
        row = []
        for c in range(board.cols):
            v = board.grid[r][c]
            if v == Cell.WHITE:
                row.append({"type": "white", "clue": None})
            elif v == Cell.BLACK:
                row.append({"type": "black", "clue": None})
            else:
                row.append({"type": "clue", "clue": int(v)})
        cells.append(row)
    return {"rows": board.rows, "cols": board.cols, "cells": cells}


def parse_board(data: dict) -> Board:
    grid = []
    for row in data["cells"]:
        gr = []
        for cell in row:
            t = cell.get("type")
            if t == "white":
                gr.append(Cell.WHITE)
            elif t == "black":
                gr.append(Cell.BLACK)
            elif t == "clue":
                gr.append(int(cell.get("clue", 0)))
            else:
                raise ValueError(f"Unknown cell type {t}")
        grid.append(gr)
    return Board(grid)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/health")
def api_health():
    ensure_catalog()
    return jsonify(
        {
            "ok": True,
            "puzzles": len(list_puzzles()),
            "solvers": list(SOLVER_CONFIGS.keys()),
        }
    )


@app.route("/api/solvers")
def api_solvers():
    return jsonify(
        [
            {
                "id": cfg.name,
                "label": cfg.label,
                "description": cfg.description,
                "use_mrv": cfg.use_mrv,
                "use_fc": cfg.use_fc,
            }
            for cfg in SOLVER_CONFIGS.values()
        ]
    )


@app.route("/api/puzzles")
def api_puzzles():
    ensure_catalog()
    puzzles = load_all_puzzles()
    return jsonify(
        [
            {
                "id": p["id"],
                "name": p["name"],
                "size": p["size"],
                "difficulty": p["difficulty"],
                "board": board_payload(p["board"]),
            }
            for p in puzzles
        ]
    )


@app.route("/api/solve", methods=["POST"])
def api_solve():
    data = request.get_json(force=True)
    board = parse_board(data["board"])
    method = data.get("method", "mrv_fc")
    record_steps = bool(data.get("record_steps", False))

    # Instant reject for structurally impossible boards (e.g. clue 4 with 2 neighbors)
    structural = board.structural_report()
    if not structural["valid"]:
        # Synthetic "steps" so the UI can walk the explanation
        steps = []
        for i, issue in enumerate(structural["issues"], 1):
            steps.append(
                {
                    "event": "structural",
                    "index": i,
                    "reason": issue["message"],
                    "rule": issue["rule"],
                    "highlights": issue["highlights"],
                }
            )
        steps.append(
            {
                "event": "exhausted",
                "reason": "Board structure alone makes every solution impossible. No search needed.",
                "message": "Structurally impossible",
            }
        )
        return jsonify(
            {
                "success": False,
                "runtime_ms": 0.0,
                "nodes": 0,
                "backtracks": 0,
                "message": "Structurally impossible",
                "structural_issues": structural["messages"],
                "structural_report": structural,
                "highlights": structural["highlights"],
                "bulbs": [],
                "illuminated": [],
                "steps": steps if record_steps else [],
                "failed": True,
                "method": method,
                "method_label": SOLVER_CONFIGS[method].label,
            }
        )

    stats = solve(
        board,
        method=method,
        record_steps=record_steps,
        step_limit=int(data.get("step_limit", 800)),
        time_limit_s=float(data.get("time_limit_s", 8)),
        node_limit=int(data.get("node_limit", 250_000)),
    )
    lit = []
    bulbs = [list(p) for p in stats.solution_bulbs]
    if stats.success:
        sol = board.copy()
        sol.bulbs = set(stats.solution_bulbs)
        imap = sol.illuminate_map()
        lit = imap
        valid = sol.is_valid_solution()
    else:
        valid = False

    return jsonify(
        {
            "success": stats.success and valid,
            "runtime_ms": round(stats.runtime_ms, 3),
            "nodes": stats.nodes,
            "backtracks": stats.backtracks,
            "message": stats.message if valid or not stats.success else "Invalid solution produced",
            "structural_issues": [],
            "structural_report": {"valid": True, "issues": [], "highlights": [], "messages": []},
            "highlights": [],
            "bulbs": bulbs,
            "illuminated": lit,
            "steps": stats.steps if record_steps else [],
            "failed": not (stats.success and valid),
            "method": method,
            "method_label": SOLVER_CONFIGS[method].label,
        }
    )


@app.route("/api/compare", methods=["POST"])
def api_compare():
    data = request.get_json(force=True)
    board = parse_board(data["board"])
    methods = data.get("methods") or list(SOLVER_CONFIGS.keys())
    results = {}
    for method in methods:
        stats = solve(board, method=method, time_limit_s=20)
        valid = False
        if stats.success:
            sol = board.copy()
            sol.bulbs = set(stats.solution_bulbs)
            valid = sol.is_valid_solution()
        results[method] = {
            "success": stats.success and valid,
            "runtime_ms": round(stats.runtime_ms, 3),
            "nodes": stats.nodes,
            "backtracks": stats.backtracks,
            "message": stats.message,
            "bulbs": [list(p) for p in stats.solution_bulbs] if valid else [],
            "label": SOLVER_CONFIGS[method].label,
        }
    return jsonify(results)


@app.route("/api/validate", methods=["POST"])
def api_validate():
    """Validate board structure and/or a bulb placement, with conflict messages."""
    data = request.get_json(force=True)
    board = parse_board(data["board"])
    if "bulbs" in data:
        board.bulbs = {tuple(p) for p in data.get("bulbs", [])}
    report = board.diagnose()
    report["valid"] = report["structurally_valid"] and (
        report["valid_solution"] if board.bulbs else True
    )
    return jsonify(report)


def _aggregate_benchmark(rows: list) -> dict:
    by_method = defaultdict(list)
    by_diff = defaultdict(lambda: defaultdict(list))
    by_size = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by_method[r["method"]].append(r)
        by_diff[r["difficulty"]][r["method"]].append(r)
        by_size[r["size"]][r["method"]].append(r)

    def pack(items):
        succ = [x for x in items if x["success"]]
        # Means over successful runs (same as avg_*).
        mean_rt = round(statistics.mean(x["runtime_ms"] for x in succ), 3) if succ else None
        mean_nodes = round(statistics.mean(x["nodes"] for x in succ), 1) if succ else None
        mean_back = round(statistics.mean(x["backtracks"] for x in succ), 1) if succ else None
        # Means over every run for this group (includes failed / unsolvable searches).
        mean_rt_all = round(statistics.mean(x["runtime_ms"] for x in items), 3) if items else None
        mean_nodes_all = round(statistics.mean(x["nodes"] for x in items), 1) if items else None
        mean_back_all = round(statistics.mean(x["backtracks"] for x in items), 1) if items else None
        return {
            "n": len(items),
            "success_count": len(succ),
            "success_rate": round(100.0 * len(succ) / len(items), 1) if items else 0.0,
            "avg_runtime_ms": mean_rt,
            "mean_runtime_ms": mean_rt,
            "median_runtime_ms": round(statistics.median(x["runtime_ms"] for x in succ), 3) if succ else None,
            "avg_nodes": mean_nodes,
            "mean_nodes": mean_nodes,
            "median_nodes": statistics.median(x["nodes"] for x in succ) if succ else None,
            "avg_backtracks": mean_back,
            "mean_backtracks": mean_back,
            "median_backtracks": statistics.median(x["backtracks"] for x in succ) if succ else None,
            "mean_runtime_ms_all": mean_rt_all,
            "mean_nodes_all": mean_nodes_all,
            "mean_backtracks_all": mean_back_all,
        }

    methods = {}
    for m in METHODS:
        methods[m] = {
            "label": SOLVER_CONFIGS[m].label,
            "short": SHORT[m],
            **pack(by_method[m]),
        }

    difficulty = {
        d: {m: pack(by_diff[d][m]) for m in METHODS}
        for d in sorted(by_diff.keys(), key=lambda x: {"easy": 0, "medium": 1, "hard": 2, "unsolvable": 3}.get(x, 9))
    }
    size = {
        s: {m: pack(by_size[s][m]) for m in METHODS}
        for s in sorted(by_size.keys(), key=lambda x: int(x.split("x")[0]) * int(x.split("x")[1]))
    }

    # Auto conclusions
    solvable_methods = {
        m: methods[m]
        for m in METHODS
        if any(r["difficulty"] != "unsolvable" and r["method"] == m and r["success"] for r in rows)
    }
    # Prefer stats only on solvable subset for "best" claims
    solv_rows = [r for r in rows if r["difficulty"] != "unsolvable"]
    solv_by = defaultdict(list)
    for r in solv_rows:
        solv_by[r["method"]].append(r)
    solv_pack = {m: pack(solv_by[m]) for m in METHODS}

    def best(metric, prefer_low=True):
        scored = [(m, solv_pack[m][metric]) for m in METHODS if solv_pack[m][metric] is not None]
        if not scored:
            return None
        scored.sort(key=lambda t: t[1], reverse=not prefer_low)
        return scored[0][0]

    conclusions = [
        f"Catalog: {len({r['puzzle_id'] for r in rows})} puzzles, {len(rows)} solver runs.",
        f"On solvable boards, fewest median nodes: {SHORT.get(best('median_nodes'), '-')} "
        f"({solv_pack.get(best('median_nodes') or 'bt', {}).get('median_nodes', '-')}).",
        f"On solvable boards, lowest median runtime: {SHORT.get(best('median_runtime_ms'), '-')} "
        f"({solv_pack.get(best('median_runtime_ms') or 'bt', {}).get('median_runtime_ms', '-')} ms).",
        f"On solvable boards, lowest mean nodes: {SHORT.get(best('mean_nodes'), '-')} "
        f"({solv_pack.get(best('mean_nodes') or 'bt', {}).get('mean_nodes', '-')}).",
        f"On solvable boards, lowest mean runtime: {SHORT.get(best('mean_runtime_ms'), '-')} "
        f"({solv_pack.get(best('mean_runtime_ms') or 'bt', {}).get('mean_runtime_ms', '-')} ms).",
        "Unsolvable demos should show 0% success for every solver.",
        "MRV alone can explore more on binary domains; FC shrinks domains; MRV+FC usually wins on nodes/backtracks.",
    ]

    return {
        "n_puzzles": len({r["puzzle_id"] for r in rows}),
        "n_runs": len(rows),
        "methods": methods,
        "solvable_methods": {m: {**solv_pack[m], "label": SOLVER_CONFIGS[m].label, "short": SHORT[m]} for m in METHODS},
        "by_difficulty": difficulty,
        "by_size": size,
        "conclusions": conclusions,
        "rows": rows,
    }


@app.route("/api/results")
def api_results():
    """Serve last saved experiment summary if present."""
    path = RESULTS_DIR / "summary.json"
    if not path.exists():
        return jsonify({"available": False, "message": "No saved results yet. Click Benchmark all puzzles."})
    summary = json.loads(path.read_text(encoding="utf-8"))
    summary["available"] = True
    summary["source"] = "saved"
    # add shorts + mean aliases so the UI can show means from saved experiments
    for m, s in summary.get("methods", {}).items():
        s["short"] = SHORT.get(m, m)
        if s.get("mean_runtime_ms") is None and s.get("avg_runtime_ms") is not None:
            s["mean_runtime_ms"] = s["avg_runtime_ms"]
        if s.get("mean_nodes") is None and s.get("avg_nodes") is not None:
            s["mean_nodes"] = s["avg_nodes"]
        if s.get("mean_backtracks") is None and s.get("avg_backtracks") is not None:
            s["mean_backtracks"] = s["avg_backtracks"]
    for diff, methods in summary.get("by_difficulty", {}).items():
        for m, s in methods.items():
            if s.get("mean_nodes") is None and s.get("avg_nodes") is not None:
                s["mean_nodes"] = s["avg_nodes"]
            if s.get("mean_runtime_ms") is None and s.get("avg_runtime_ms") is not None:
                s["mean_runtime_ms"] = s["avg_runtime_ms"]
            if s.get("mean_backtracks") is None and s.get("avg_backtracks") is not None:
                s["mean_backtracks"] = s["avg_backtracks"]
    for sz, methods in summary.get("by_size", {}).items():
        for m, s in methods.items():
            if s.get("mean_nodes") is None and s.get("avg_nodes") is not None:
                s["mean_nodes"] = s["avg_nodes"]
    return jsonify(summary)


@app.route("/api/benchmark", methods=["POST"])
def api_benchmark():
    """Run all solvers on the full puzzle catalog (solvable + unsolvable)."""
    ensure_catalog()
    puzzles = load_all_puzzles()
    data = request.get_json(silent=True) or {}
    include_unsolvable = bool(data.get("include_unsolvable", True))
    methods = data.get("methods") or METHODS

    rows = []
    for p in puzzles:
        if not include_unsolvable and p["difficulty"] == "unsolvable":
            continue
        for method in methods:
            stats = solve(p["board"], method=method, time_limit_s=8.0, node_limit=800_000)
            valid = False
            if stats.success:
                sol = p["board"].copy()
                sol.bulbs = set(stats.solution_bulbs)
                valid = sol.is_valid_solution()
            # For unsolvable puzzles, success should be False
            expected_fail = p["difficulty"] == "unsolvable"
            ok = (not valid) if expected_fail else valid
            rows.append(
                {
                    "puzzle_id": p["id"],
                    "size": p["size"],
                    "difficulty": p["difficulty"],
                    "method": method,
                    "label": SOLVER_CONFIGS[method].label,
                    "success": valid,
                    "correct_behavior": ok,  # True if matched expected solvability
                    "runtime_ms": round(stats.runtime_ms, 3),
                    "nodes": stats.nodes,
                    "backtracks": stats.backtracks,
                    "message": stats.message,
                }
            )

    summary = _aggregate_benchmark(rows)
    summary["available"] = True
    summary["source"] = "live"
    # Persist when the filesystem allows it (local). Vercel is read-only under /var/task.
    try:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        (RESULTS_DIR / "live_benchmark.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
    except OSError:
        pass
    return jsonify(summary)


@app.route("/figures/<path:filename>")
def figures(filename):
    return send_from_directory(ROOT / "report" / "figures", filename)


def main():
    ensure_catalog()
    port = int(os.environ.get("AKARI_PORT", "5050"))
    host = os.environ.get("AKARI_HOST", "127.0.0.1")
    print(f"Akari CSP app: http://{host}:{port}")
    app.run(host=host, port=port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
