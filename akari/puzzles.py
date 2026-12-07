"""Load and generate Akari puzzles."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .board import Board, Cell
from .solvers import solve


PUZZLE_DIR = Path(__file__).resolve().parent.parent / "puzzles"


def load_puzzle_file(path: Path) -> Tuple[str, Board, dict]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        meta = {k: v for k, v in data.items() if k not in ("grid", "lines")}
        if "lines" in data:
            board = Board.from_strings(data["lines"])
        else:
            board = Board(data["grid"])
        name = data.get("name", path.stem)
        return name, board, meta

    lines = text.splitlines()
    meta: dict = {}
    grid_lines: List[str] = []
    for ln in lines:
        if ln.startswith("@"):
            if ":" in ln:
                k, v = ln[1:].split(":", 1)
                meta[k.strip()] = v.strip()
        elif ln.strip() and not ln.strip().startswith("//"):
            grid_lines.append(ln)
    name = meta.get("name", path.stem)
    return name, Board.from_strings(grid_lines), meta


def list_puzzles(directory: Optional[Path] = None) -> List[Path]:
    directory = directory or PUZZLE_DIR
    return sorted(directory.glob("*.txt")) + sorted(directory.glob("*.json"))


def load_all_puzzles(directory: Optional[Path] = None) -> List[dict]:
    out = []
    for path in list_puzzles(directory):
        name, board, meta = load_puzzle_file(path)
        out.append(
            {
                "id": path.stem,
                "name": name,
                "path": str(path),
                "board": board,
                "meta": meta,
                "size": f"{board.rows}x{board.cols}",
                "difficulty": meta.get("difficulty", "medium"),
            }
        )
    return out


def board_to_lines(board: Board) -> List[str]:
    lines = []
    for r in range(board.rows):
        chars = []
        for c in range(board.cols):
            v = board.grid[r][c]
            if v == Cell.WHITE:
                chars.append(".")
            elif v == Cell.BLACK:
                chars.append("#")
            else:
                chars.append(str(v))
        lines.append("".join(chars))
    return lines


def save_puzzle(
    path: Path,
    board: Board,
    name: str,
    difficulty: str = "medium",
    notes: str = "",
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"@name: {name}",
        f"@difficulty: {difficulty}",
        f"@size: {board.rows}x{board.cols}",
    ]
    if notes:
        lines.append(f"@notes: {notes}")
    lines.append("")
    lines.extend(board_to_lines(board))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


HANDCRAFTED: List[Tuple[str, str, List[str]]] = [
    ("p01_easy_3x3", "easy", ["#1#", "...", "#1#"]),
    ("p02_easy_3x3", "easy", ["1#1", ".#.", "1#1"]),
    ("p03_easy_4x4", "easy", ["1..1", ".##.", ".##.", "1..1"]),
    ("p04_easy_4x4", "easy", [".2..", "#..#", "#..#", "..2."]),
    ("p05_easy_5x5", "easy", ["1...1", ".###.", ".#.#.", ".###.", "1...1"]),
    ("p06_easy_5x5", "easy", ["..1..", ".#.#.", "1.#.1", ".#.#.", "..1.."]),
    ("p07_easy_5x5", "easy", ["#...#", ".1.1.", ".....", ".1.1.", "#...#"]),
    ("p08_easy_6x6", "easy", ["1....1", ".#..#.", "..##..", "..##..", ".#..#.", "1....1"]),
    ("p09_med_5x5", "medium", [".1.1.", ".....", "1.#.1", ".....", ".1.1."]),
    ("p10_med_5x5", "medium", ["..2..", ".#.#.", "2...2", ".#.#.", "..2.."]),
    ("p11_med_6x6", "medium", [".1..1.", "......", "1.##.1", "1.##.1", "......", ".1..1."]),
    ("p12_med_6x6", "medium", ["1....1", ".#..#.", "..11..", "..11..", ".#..#.", "1....1"]),
    ("p13_med_7x7", "medium", [
        "1.....#", ".#.#...", "...#.#.", ".#...#.", ".#.#...", "...#.#.", "#.....1",
    ]),
    ("p14_med_7x7", "medium", [
        "..1.1..", ".#...#.", "1....1.", ".#.#.#.", ".1....1", ".#...#.", "..1.1..",
    ]),
    ("p16_hard_7x7", "hard", [
        "0.....0", ".#.#.#.", ".......", ".#.#.#.", ".......", ".#.#.#.", "0.....0",
    ]),
    ("p17_hard_8x8", "hard", [
        "1......1", ".##..##.", ".#....#.", "..#..#..", "..#..#..", ".#....#.", ".##..##.", "1......1",
    ]),
    ("p18_hard_8x8", "hard", [
        ".1.2.1..", "........", "1.##.#.1", "..#..#..", "..#..#..", "1.#.##.1", "........", "..1.2.1.",
    ]),
    ("p19_hard_8x8", "hard", [
        "#......#", ".1.##.1.", "........", ".#....#.", ".#....#.", "........", ".1.##.1.", "#......#",
    ]),
    ("p20_hard_9x9", "hard", [
        ".1.....1.", ".........", "1.##.##.1", "..#...#..", "..#.#.#..", "..#...#..",
        "1.##.##.1", ".........", ".1.....1.",
    ]),
]

# unsolvable demo boards
UNSOLVABLE: List[Tuple[str, str, List[str]]] = [
    ("u01_clue_overflow_3x3", "unsolvable", ["4..", "...", "..."]),
    ("u02_forced_see_3x3", "unsolvable", ["1.1", "...", "1.1"]),
    ("u03_zero_blocks_light_3x3", "unsolvable", [".0.", "0#0", ".0."]),
    ("u04_conflicting_clues_4x4", "unsolvable", ["2.2.", "....", "....", "2.2."]),
    ("u05_impossible_3x3", "unsolvable", [".1.", "1#1", ".1."]),
    ("u06_overconstrained_4x4", "unsolvable", ["2..2", "....", "....", "2..2"]),
]


def _random_solvable(
    rows: int,
    cols: int,
    wall_prob: float,
    clue_frac: float,
    rng: random.Random,
    attempts: int = 80,
) -> Optional[Board]:
    for _ in range(attempts):
        grid = [[Cell.WHITE for _ in range(cols)] for _ in range(rows)]
        for r in range(rows):
            for c in range(cols):
                if rng.random() < wall_prob:
                    grid[r][c] = Cell.BLACK

        whites = [(r, c) for r in range(rows) for c in range(cols) if grid[r][c] == Cell.WHITE]
        if len(whites) < 2:
            continue

        board = Board(grid)
        bulbs: set = set()
        order = list(whites)
        rng.shuffle(order)
        for cell in order:
            if any(v in bulbs for v in board.visible_from(*cell)):
                continue
            if rng.random() < 0.45:
                bulbs.add(cell)

        board.bulbs = set(bulbs)
        lit = board.illuminate_map()
        for r, c in whites:
            if lit[r][c]:
                continue
            if not any(v in board.bulbs for v in board.visible_from(r, c)):
                board.bulbs.add((r, c))
                lit = board.illuminate_map()

        if not board.all_white_illuminated() or board.bulbs_see_each_other():
            continue

        walls = [(r, c) for r in range(rows) for c in range(cols) if grid[r][c] == Cell.BLACK]
        rng.shuffle(walls)
        n_clues = max(1, int(len(walls) * clue_frac)) if walls else 0
        for (r, c) in walls[:n_clues]:
            count = sum(1 for p in board.neighbors4(r, c) if p in board.bulbs)
            if 0 <= count <= 4:
                grid[r][c] = count

        candidate = Board(grid)
        stats = solve(candidate, method="mrv_fc", time_limit_s=2.0, node_limit=200_000)
        if stats.success:
            sol = Board(grid, stats.solution_bulbs)
            if sol.is_valid_solution():
                return candidate
    return None


def generate_catalog(directory: Optional[Path] = None, seed: int = 7) -> List[Path]:
    """Write handcrafted + generated puzzles (≥30 verified instances)."""
    directory = directory or PUZZLE_DIR
    directory.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []

    for pid, diff, lines in HANDCRAFTED:
        board = Board.from_strings(lines)
        path = directory / f"{pid}.txt"
        save_puzzle(path, board, name=pid, difficulty=diff)
        written.append(path)

    for pid, diff, lines in UNSOLVABLE:
        board = Board.from_strings(lines)
        path = directory / f"{pid}.txt"
        save_puzzle(
            path,
            board,
            name=pid,
            difficulty=diff,
            notes="Intentionally unsolvable demo instance",
        )
        written.append(path)

    rng = random.Random(seed)
    specs = [
        (6, 4, 4, 0.15, 0.60, "easy", "g_easy_4x4"),
        (6, 5, 5, 0.18, 0.55, "easy", "g_easy_5x5"),
        (6, 6, 6, 0.20, 0.50, "medium", "g_med_6x6"),
        (6, 7, 7, 0.22, 0.50, "medium", "g_med_7x7"),
        (6, 8, 8, 0.22, 0.45, "hard", "g_hard_8x8"),
        (4, 9, 9, 0.20, 0.40, "hard", "g_hard_9x9"),
    ]
    for count, rows, cols, wp, cf, diff, prefix in specs:
        made = 0
        tries = 0
        while made < count and tries < count * 60:
            tries += 1
            board = _random_solvable(rows, cols, wp, cf, rng)
            if board is None:
                continue
            pid = f"{prefix}_{made + 1:02d}"
            path = directory / f"{pid}.txt"
            save_puzzle(path, board, name=pid, difficulty=diff, notes="generated")
            written.append(path)
            made += 1
    return written


def puzzle_summary(puzzles: Sequence[dict]) -> Dict[str, int]:
    by_diff: Dict[str, int] = {}
    for p in puzzles:
        d = str(p.get("difficulty", "medium"))
        by_diff[d] = by_diff.get(d, 0) + 1
    return by_diff
