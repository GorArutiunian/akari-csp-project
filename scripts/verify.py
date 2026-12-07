#!/usr/bin/env python3
"""Quick check that solvers and sample puzzles still behave."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from akari.board import Board
from akari.puzzles import load_all_puzzles
from akari.solvers import SOLVER_CONFIGS, solve


def fail(msg: str) -> None:
    print(f"FAIL  {msg}")
    raise SystemExit(1)


def ok(msg: str) -> None:
    print(f"OK    {msg}")


def main() -> None:
    puzzles = load_all_puzzles()
    if len(puzzles) < 30:
        fail(f"Need at least 30 puzzles, found {len(puzzles)}")
    ok(f"{len(puzzles)} puzzles loaded")

    by_id = {p["id"]: p for p in puzzles}
    for pid in ("p01_easy_3x3", "p10_med_5x5", "p17_hard_8x8"):
        if pid not in by_id:
            fail(f"Missing expected puzzle {pid}")

    methods = list(SOLVER_CONFIGS.keys())
    solvable = [p for p in puzzles if p["difficulty"] != "unsolvable"]
    unsolvable = [p for p in puzzles if p["difficulty"] == "unsolvable"]

    checked = 0
    for p in solvable:
        board = p["board"]
        if board.structural_issues():
            fail(f"{p['id']} should be structurally valid: {board.structural_issues()}")

        sample = checked < 12 or p["difficulty"] == "hard" or p["id"].startswith("p1")
        targets = methods if sample else ["mrv_fc"]
        for method in targets:
            stats = solve(board, method=method, time_limit_s=15, node_limit=1_500_000)
            if not stats.success:
                fail(f"{p['id']} / {method}: {stats.message}")
            sol = board.copy()
            sol.bulbs = set(stats.solution_bulbs)
            if not sol.is_valid_solution():
                fail(f"{p['id']} / {method}: bad solution")
        checked += 1
    ok(f"Checked {checked} solvable puzzles")

    for p in unsolvable:
        for method in methods:
            stats = solve(p["board"], method=method, time_limit_s=5, node_limit=200_000)
            if stats.success:
                sol = p["board"].copy()
                sol.bulbs = set(stats.solution_bulbs)
                if sol.is_valid_solution():
                    fail(f"{p['id']} / {method} unexpectedly solved an unsolvable board")
    ok(f"Checked {len(unsolvable)} unsolvable demos")

    bad = Board.from_strings(["...", "...", "..."])
    bad.bulbs = {(0, 0), (0, 2)}
    msgs = " ".join(bad.diagnose()["messages"])
    if "see each other" not in msgs:
        fail(f"Expected visibility conflict message, got: {msgs}")
    ok("Conflict messages look fine")

    for rel in (
        "results/experiment_results.csv",
        "results/summary.json",
        "report/Light_Up_Akari_Final_Report.pdf",
        "report/figures/dashboard.png",
    ):
        path = ROOT / rel
        if not path.exists() or path.stat().st_size < 10:
            fail(f"Missing/empty artifact: {rel}")
    ok("Report files are present")

    summary = json.loads((ROOT / "results/summary.json").read_text(encoding="utf-8"))
    if summary.get("n_puzzles", 0) < 30:
        fail("summary.json has fewer than 30 puzzles")
    ok("Saved experiment summary looks OK")

    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
