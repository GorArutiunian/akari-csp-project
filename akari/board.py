"""Akari board helpers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Iterable, List, Optional, Sequence, Tuple


class Cell(IntEnum):
    WHITE = -1
    BLACK = -2  # unnumbered wall


Coord = Tuple[int, int]


@dataclass
class Board:
    """Mutable Akari board.

    grid[r][c] is either Cell.WHITE, Cell.BLACK, or an int clue 0-4.
    bulbs is a set of (r, c) white cells that currently hold a bulb.
    """

    rows: int
    cols: int
    grid: List[List[int]]
    bulbs: set

    def __init__(
        self,
        grid: Sequence[Sequence[int]],
        bulbs: Optional[Iterable[Coord]] = None,
    ):
        self.rows = len(grid)
        self.cols = len(grid[0]) if self.rows else 0
        self.grid = [list(row) for row in grid]
        self.bulbs = set(bulbs or [])
        for r, c in self.bulbs:
            if not self.is_white(r, c):
                raise ValueError(f"Bulb on non-white cell {(r, c)}")

    def copy(self) -> "Board":
        return Board(self.grid, self.bulbs)

    def is_inside(self, r: int, c: int) -> bool:
        return 0 <= r < self.rows and 0 <= c < self.cols

    def is_white(self, r: int, c: int) -> bool:
        return self.is_inside(r, c) and self.grid[r][c] == Cell.WHITE

    def is_wall(self, r: int, c: int) -> bool:
        return self.is_inside(r, c) and self.grid[r][c] != Cell.WHITE

    def clue_at(self, r: int, c: int) -> Optional[int]:
        if not self.is_inside(r, c):
            return None
        v = self.grid[r][c]
        if v >= 0:
            return int(v)
        return None

    def white_cells(self) -> List[Coord]:
        return [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
            if self.grid[r][c] == Cell.WHITE
        ]

    def numbered_cells(self) -> List[Tuple[Coord, int]]:
        out = []
        for r in range(self.rows):
            for c in range(self.cols):
                v = self.grid[r][c]
                if v >= 0:
                    out.append(((r, c), int(v)))
        return out

    def neighbors4(self, r: int, c: int) -> List[Coord]:
        out = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if self.is_inside(nr, nc):
                out.append((nr, nc))
        return out

    def visible_from(self, r: int, c: int) -> List[Coord]:
        """White cells visible from (r,c), not including itself."""
        visible: List[Coord] = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            while self.is_inside(nr, nc) and not self.is_wall(nr, nc):
                visible.append((nr, nc))
                nr += dr
                nc += dc
        return visible

    def illuminate_map(self) -> List[List[bool]]:
        lit = [[False] * self.cols for _ in range(self.rows)]
        for br, bc in self.bulbs:
            lit[br][bc] = True
            for vr, vc in self.visible_from(br, bc):
                lit[vr][vc] = True
        return lit

    def place_bulb(self, r: int, c: int) -> None:
        if not self.is_white(r, c):
            raise ValueError(f"Cannot place bulb at {(r, c)}")
        self.bulbs.add((r, c))

    def remove_bulb(self, r: int, c: int) -> None:
        self.bulbs.discard((r, c))

    # --- Constraint helpers -------------------------------------------------

    def bulbs_see_each_other(self) -> bool:
        for br, bc in self.bulbs:
            for vr, vc in self.visible_from(br, bc):
                if (vr, vc) in self.bulbs:
                    return True
        return False

    def clue_violation(self, hard: bool = False) -> bool:
        """Return True if a numbered cell is already violated.

        If hard=False (partial assignment), only check too-many bulbs.
        If hard=True (complete), also check exact count and too-few when
        no remaining adjacent whites are unassigned (caller manages that).
        """
        for (r, c), clue in self.numbered_cells():
            adj = self.neighbors4(r, c)
            bulb_count = sum(1 for p in adj if p in self.bulbs)
            if bulb_count > clue:
                return True
            if hard and bulb_count != clue:
                return True
        return False

    def all_white_illuminated(self) -> bool:
        lit = self.illuminate_map()
        for r, c in self.white_cells():
            if not lit[r][c]:
                return False
        return True

    def is_valid_solution(self) -> bool:
        if self.bulbs_see_each_other():
            return False
        if self.clue_violation(hard=True):
            return False
        if not self.all_white_illuminated():
            return False
        return True

    def structural_issues(self) -> List[str]:
        """Validate board structure before solving (no bulb placement required)."""
        return [item["message"] for item in self.structural_report()["issues"]]

    def structural_report(self) -> dict:
        """Detailed structural validation with highlighted cells."""
        issues: List[dict] = []
        if self.rows < 1 or self.cols < 1:
            issues.append(
                {
                    "message": "Board must have positive dimensions.",
                    "highlights": [],
                    "rule": "dimensions",
                }
            )
        if any(len(row) != self.cols for row in self.grid):
            issues.append(
                {
                    "message": "All rows must have the same width.",
                    "highlights": [],
                    "rule": "shape",
                }
            )
        for r in range(self.rows):
            for c in range(self.cols):
                v = self.grid[r][c]
                if v not in (Cell.WHITE, Cell.BLACK) and not (0 <= v <= 4):
                    issues.append(
                        {
                            "message": f"Invalid cell value {v} at ({r},{c}).",
                            "highlights": [[r, c]],
                            "rule": "cell_value",
                        }
                    )
                if isinstance(v, int) and v >= 0:
                    adj = [p for p in self.neighbors4(r, c) if self.is_white(*p)]
                    if v > len(adj):
                        issues.append(
                            {
                                "message": (
                                    f"Clue {v} at ({r},{c}) needs {v} adjacent bulbs, "
                                    f"but only {len(adj)} adjacent white cell(s) exist "
                                    f"{[f'({a},{b})' for a,b in adj] or '[]'}. "
                                    f"This board can never be solved."
                                ),
                                "highlights": [[r, c]] + [list(p) for p in adj],
                                "rule": "clue_overflow",
                            }
                        )
        if not self.white_cells():
            issues.append(
                {
                    "message": "Board has no white cells to place bulbs.",
                    "highlights": [],
                    "rule": "no_white",
                }
            )
        highlights: List[List[int]] = []
        seen = set()
        for item in issues:
            for h in item["highlights"]:
                key = tuple(h)
                if key not in seen:
                    seen.add(key)
                    highlights.append(h)
        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "highlights": highlights,
            "messages": [i["message"] for i in issues],
        }

    def diagnose(self) -> dict:
        """Explain board-structure and bulb-placement conflicts with highlights."""
        messages: List[str] = []
        highlight: List[Coord] = []
        structural = self.structural_issues()
        lit = self.illuminate_map()

        if self.bulbs:
            seen_pairs = set()
            for br, bc in sorted(self.bulbs):
                for vr, vc in self.visible_from(br, bc):
                    if (vr, vc) not in self.bulbs:
                        continue
                    pair = tuple(sorted([(br, bc), (vr, vc)]))
                    if pair in seen_pairs:
                        continue
                    seen_pairs.add(pair)
                    messages.append(
                        f"Two bulbs see each other: ({br},{bc}) and ({vr},{vc})."
                    )
                    highlight.extend(pair)

            for (r, c), clue in self.numbered_cells():
                adj = [p for p in self.neighbors4(r, c) if self.is_white(*p)]
                count = sum(1 for p in adj if p in self.bulbs)
                if count == clue:
                    continue
                if count > clue:
                    messages.append(
                        f"Clue overflow at ({r},{c}): needs {clue} adjacent bulb(s), has {count}."
                    )
                else:
                    messages.append(
                        f"Clue shortfall at ({r},{c}): needs {clue} adjacent bulb(s), has {count}."
                    )
                highlight.append((r, c))
                highlight.extend([p for p in adj if p in self.bulbs])

            dark = [(r, c) for r, c in self.white_cells() if not lit[r][c]]
            if dark:
                messages.append(
                    f"{len(dark)} white cell(s) are not illuminated "
                    f"(e.g. ({dark[0][0]},{dark[0][1]}))."
                )
                highlight.extend(dark[:12])

            if not messages and not structural:
                messages.append("Placement satisfies all Akari constraints.")
        elif not structural:
            messages.append("Board structure is valid. No bulbs placed yet.")

        uniq: List[Coord] = []
        seen = set()
        for p in highlight:
            if p not in seen:
                seen.add(p)
                uniq.append(p)

        return {
            "structurally_valid": len(structural) == 0,
            "valid_solution": bool(self.bulbs) and self.is_valid_solution(),
            "structural_issues": structural,
            "messages": structural + messages,
            "highlights": [list(p) for p in uniq],
            "see_conflict": self.bulbs_see_each_other() if self.bulbs else False,
            "clue_violation": self.clue_violation(hard=True) if self.bulbs else False,
            "all_lit": self.all_white_illuminated() if self.bulbs else False,
            "illuminated": lit,
        }

    def partial_consistent(self, assigned: Optional[set] = None) -> bool:
        """Check constraints that can already fail on a partial assignment.

        assigned: set of white cells whose bulb/no-bulb decision is fixed.
        Unassigned whites are treated as possibly receiving a bulb later,
        except visibility: two placed bulbs must never see each other, and
        clues must not already exceed their number.
        """
        if self.bulbs_see_each_other():
            return False
        if self.clue_violation(hard=False):
            return False

        # If all adjacent whites of a clue are assigned, count must be exact.
        assigned = assigned or set()
        for (r, c), clue in self.numbered_cells():
            adj_white = [p for p in self.neighbors4(r, c) if self.is_white(*p)]
            if all(p in assigned for p in adj_white):
                bulb_count = sum(1 for p in adj_white if p in self.bulbs)
                if bulb_count != clue:
                    return False
        return True

    # --- Serialization ------------------------------------------------------

    def to_strings(self) -> List[str]:
        lines = []
        for r in range(self.rows):
            chars = []
            for c in range(self.cols):
                v = self.grid[r][c]
                if (r, c) in self.bulbs:
                    chars.append("L")
                elif v == Cell.WHITE:
                    chars.append(".")
                elif v == Cell.BLACK:
                    chars.append("#")
                else:
                    chars.append(str(v))
            lines.append("".join(chars))
        return lines

    def __str__(self) -> str:
        return "\n".join(self.to_strings())

    @staticmethod
    def from_strings(lines: Sequence[str]) -> "Board":
        """Parse a puzzle from text rows.

        '.' white, '#' unnumbered black, '0'-'4' numbered black,
        'L'/'B' optional pre-placed bulb (treated as white + bulb).
        """
        cleaned = [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("//")]
        if not cleaned:
            raise ValueError("Empty puzzle")
        # Optional first line with dimensions
        if cleaned[0][0].isdigit() and all(ch.isdigit() or ch.isspace() for ch in cleaned[0]):
            cleaned = cleaned[1:]
        cols = max(len(ln) for ln in cleaned)
        grid: List[List[int]] = []
        bulbs = set()
        for r, ln in enumerate(cleaned):
            row: List[int] = []
            for c, ch in enumerate(ln.ljust(cols)):
                if ch in ". ":
                    row.append(Cell.WHITE)
                elif ch in "#X":
                    row.append(Cell.BLACK)
                elif ch.isdigit():
                    row.append(int(ch))
                elif ch in "LB*":
                    row.append(Cell.WHITE)
                    bulbs.add((r, c))
                else:
                    raise ValueError(f"Unknown cell '{ch}' at {(r, c)}")
            grid.append(row)
        return Board(grid, bulbs)

    def to_dict(self) -> dict:
        return {
            "rows": self.rows,
            "cols": self.cols,
            "grid": self.grid,
            "bulbs": [list(p) for p in sorted(self.bulbs)],
        }

    @staticmethod
    def from_dict(data: dict) -> "Board":
        bulbs = {tuple(p) for p in data.get("bulbs", [])}
        return Board(data["grid"], bulbs)
