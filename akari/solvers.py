"""Akari CSP solvers: BT, MRV, FC, MRV+FC."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set, Tuple

from .board import Board, Cell, Coord


@dataclass
class SolveStats:
    nodes: int = 0
    backtracks: int = 0
    runtime_ms: float = 0.0
    success: bool = False
    solution_bulbs: List[Coord] = field(default_factory=list)
    steps: List[dict] = field(default_factory=list)
    message: str = ""


@dataclass
class SolverConfig:
    name: str
    use_mrv: bool = False
    use_fc: bool = False
    label: str = ""
    description: str = ""


SOLVER_CONFIGS: Dict[str, SolverConfig] = {
    "bt": SolverConfig(
        name="bt",
        use_mrv=False,
        use_fc=False,
        label="Basic Backtracking",
        description="Plain backtracking over white cells in board order.",
    ),
    "mrv": SolverConfig(
        name="mrv",
        use_mrv=True,
        use_fc=False,
        label="Backtracking + MRV",
        description="Picks the white cell with the fewest legal values left.",
    ),
    "fc": SolverConfig(
        name="fc",
        use_mrv=False,
        use_fc=True,
        label="Backtracking + Forward Checking",
        description="After each assignment, prune domains of open cells.",
    ),
    "mrv_fc": SolverConfig(
        name="mrv_fc",
        use_mrv=True,
        use_fc=True,
        label="MRV + Forward Checking",
        description="MRV ordering plus forward checking.",
    ),
}

SOLVERS = SOLVER_CONFIGS  # public alias


class AkariCSP:
    """Binary CSP over white cells: domain {0,1} where 1 = bulb."""

    def __init__(self, board: Board):
        self.board = board.copy()
        self.board.bulbs.clear()
        self.variables: List[Coord] = self.board.white_cells()
        self.var_index = {v: i for i, v in enumerate(self.variables)}
        # Precompute visibility pairs and clue adjacency.
        self.visible: Dict[Coord, List[Coord]] = {
            v: self.board.visible_from(*v) for v in self.variables
        }
        self.clues = self.board.numbered_cells()
        self.adj_of_clue: Dict[Coord, List[Coord]] = {}
        for (cr, cc), clue in self.clues:
            self.adj_of_clue[(cr, cc)] = [
                p for p in self.board.neighbors4(cr, cc) if self.board.is_white(*p)
            ]

    def legal_values(
        self,
        var: Coord,
        assignment: Dict[Coord, int],
        domains: Dict[Coord, Set[int]],
    ) -> List[int]:
        """Return currently legal values for var given assignment/domains."""
        return sorted(domains[var])

    def is_consistent(self, var: Coord, value: int, assignment: Dict[Coord, int]) -> bool:
        """Check local consistency of assigning value to var."""
        return self.consistency_reason(var, value, assignment) is None

    def consistency_reason(
        self, var: Coord, value: int, assignment: Dict[Coord, int]
    ) -> Optional[str]:
        """Return None if OK, otherwise a human-readable conflict reason."""
        if value == 1:
            for other in self.visible[var]:
                if assignment.get(other, 0) == 1:
                    return (
                        f"bulb at {var} would see existing bulb at {other} "
                        f"(visibility constraint)"
                    )
            for (cr, cc), clue in self.clues:
                adj = self.adj_of_clue[(cr, cc)]
                if var not in adj:
                    continue
                bulbs = sum(1 for p in adj if (p == var and value == 1) or assignment.get(p) == 1)
                if bulbs > clue:
                    return (
                        f"placing bulb at {var} overfills clue {clue} at {(cr, cc)} "
                        f"(now {bulbs} adjacent bulbs)"
                    )
                assigned_all = all(p == var or p in assignment for p in adj)
                if assigned_all and bulbs != clue:
                    return (
                        f"clue {clue} at {(cr, cc)} ends with {bulbs} adjacent bulbs "
                        f"after assigning bulb at {var}"
                    )
        else:
            for (cr, cc), clue in self.clues:
                adj = self.adj_of_clue[(cr, cc)]
                if var not in adj:
                    continue
                assigned_all = all(p == var or p in assignment for p in adj)
                if assigned_all:
                    bulbs = sum(1 for p in adj if p != var and assignment.get(p) == 1)
                    if bulbs != clue:
                        return (
                            f"leaving {var} empty finalizes clue {clue} at {(cr, cc)} "
                            f"with only {bulbs} adjacent bulb(s)"
                        )
        return None

    def illumination_satisfied(self, assignment: Dict[Coord, int]) -> bool:
        """All whites illuminated under complete assignment."""
        bulbs = {v for v, val in assignment.items() if val == 1}
        lit: Set[Coord] = set(bulbs)
        for b in bulbs:
            lit.update(self.visible[b])
        return all(v in lit for v in self.variables)

    def forward_check(
        self,
        var: Coord,
        value: int,
        assignment: Dict[Coord, int],
        domains: Dict[Coord, Set[int]],
    ) -> Optional[Dict[Coord, Set[int]]]:
        """Prune domains; return pruned removals or None on wipeout.

        Returns a dict of {coord: removed_values} for undo, or None if failure.
        On failure, any partial domain edits made here are reverted before return.
        """
        removals: Dict[Coord, Set[int]] = {}

        def remove(u: Coord, val: int) -> bool:
            if u in assignment:
                return True
            if val not in domains[u]:
                return True
            domains[u].discard(val)
            removals.setdefault(u, set()).add(val)
            return len(domains[u]) > 0

        def fail() -> None:
            # Critical: revert partial prunes so the search stays sound.
            self.undo_fc(domains, removals)
            removals.clear()

        if value == 1:
            # No other visible cell can be a bulb
            for other in self.visible[var]:
                if other in assignment:
                    continue
                if not remove(other, 1):
                    fail()
                    return None
            # Clue adjacency forcing
            for (cr, cc), clue in self.clues:
                adj = self.adj_of_clue[(cr, cc)]
                if var not in adj:
                    continue
                bulbs = sum(
                    1
                    for p in adj
                    if assignment.get(p) == 1 or (p == var and value == 1)
                )
                remaining = [p for p in adj if p not in assignment and p != var]
                need = clue - bulbs
                if need < 0:
                    fail()
                    return None
                if need == 0:
                    for p in remaining:
                        if not remove(p, 1):
                            fail()
                            return None
                if need == len(remaining):
                    for p in remaining:
                        if not remove(p, 0):
                            fail()
                            return None
        else:
            # value == 0: update clue forcing
            for (cr, cc), clue in self.clues:
                adj = self.adj_of_clue[(cr, cc)]
                if var not in adj:
                    continue
                bulbs = sum(1 for p in adj if assignment.get(p) == 1)
                remaining = [p for p in adj if p not in assignment and p != var]
                need = clue - bulbs
                if need < 0 or need > len(remaining):
                    fail()
                    return None
                if need == 0:
                    for p in remaining:
                        if not remove(p, 1):
                            fail()
                            return None
                if need == len(remaining):
                    for p in remaining:
                        if not remove(p, 0):
                            fail()
                            return None

        return removals

    def undo_fc(self, domains: Dict[Coord, Set[int]], removals: Dict[Coord, Set[int]]) -> None:
        for u, vals in removals.items():
            domains[u].update(vals)

    def select_var(
        self,
        assignment: Dict[Coord, int],
        domains: Dict[Coord, Set[int]],
        use_mrv: bool,
    ) -> Coord:
        unassigned = [v for v in self.variables if v not in assignment]
        if not use_mrv:
            return unassigned[0]
        # MRV: fewest remaining values; tie-break by degree (constraints)
        def degree(v: Coord) -> int:
            return len(self.visible[v]) + sum(
                1 for adj in self.adj_of_clue.values() if v in adj
            )

        return min(
            unassigned,
            key=lambda v: (len(domains[v]), -degree(v), self.var_index[v]),
        )


def solve(
    board: Board,
    method: str = "mrv_fc",
    record_steps: bool = False,
    step_limit: int = 5000,
    node_limit: int = 2_000_000,
    time_limit_s: float = 30.0,
) -> SolveStats:
    """Solve an Akari board with the named CSP configuration."""
    if method not in SOLVER_CONFIGS:
        raise ValueError(f"Unknown method '{method}'. Choose from {list(SOLVER_CONFIGS)}")

    cfg = SOLVER_CONFIGS[method]
    csp = AkariCSP(board)
    stats = SolveStats()
    assignment: Dict[Coord, int] = {}
    domains: Dict[Coord, Set[int]] = {v: {0, 1} for v in csp.variables}

    # Seed domains if board already has bulbs (editor rare case)
    for b in board.bulbs:
        if b in domains:
            domains[b] = {1}

    t0 = time.perf_counter()

    def elapsed() -> float:
        return time.perf_counter() - t0

    def record(event: str, **kwargs) -> None:
        if not record_steps or len(stats.steps) >= step_limit:
            return
        stats.steps.append({"event": event, **kwargs})

    def backtrack() -> bool:
        if elapsed() > time_limit_s or stats.nodes >= node_limit:
            return False
        if len(assignment) == len(csp.variables):
            if csp.illumination_satisfied(assignment):
                return True
            stats.backtracks += 1
            bulbs = {u for u, val in assignment.items() if val == 1}
            lit = set(bulbs)
            for b in bulbs:
                lit.update(csp.visible[b])
            dark = [list(v) for v in csp.variables if v not in lit][:8]
            record(
                "fail_illumination",
                reason="complete assignment still leaves white cells dark",
                dark_cells=dark,
            )
            return False

        var = csp.select_var(assignment, domains, cfg.use_mrv)
        # Prefer 1 then 0 (bulb before empty) to satisfy illumination sooner.
        values = sorted(domains[var], reverse=True)

        record(
            "select",
            cell=list(var),
            domain=list(values),
            mrv=cfg.use_mrv,
            why="MRV: fewest legal values" if cfg.use_mrv else "chronological next variable",
        )

        if not values:
            stats.backtracks += 1
            record(
                "empty_domain",
                cell=list(var),
                reason=f"cell {var} has no legal values left (dead end)",
            )
            return False

        for value in values:
            stats.nodes += 1
            reason = csp.consistency_reason(var, value, assignment)
            if reason is not None:
                record(
                    "reject",
                    cell=list(var),
                    value=value,
                    reason=reason,
                )
                continue

            assignment[var] = value
            record(
                "assign",
                cell=list(var),
                value=value,
                label="BULB" if value == 1 else "empty",
            )

            removals = None
            ok = True
            if cfg.use_fc:
                removals = csp.forward_check(var, value, assignment, domains)
                if removals is None:
                    ok = False
                    record(
                        "fc_wipeout",
                        cell=list(var),
                        value=value,
                        reason="forward checking wiped a domain (contradiction)",
                    )
                else:
                    record(
                        "fc",
                        cell=list(var),
                        pruned={f"{r},{c}": sorted(vs) for (r, c), vs in removals.items()},
                    )

            if ok and backtrack():
                return True

            # undo
            del assignment[var]
            if removals is not None:
                csp.undo_fc(domains, removals)
            stats.backtracks += 1
            record(
                "backtrack",
                cell=list(var),
                value=value,
                reason="both choices failed; undo and try something else",
            )

        return False

    # Empty board edge case
    if not csp.variables:
        stats.success = True
        stats.runtime_ms = (time.perf_counter() - t0) * 1000
        return stats

    success = backtrack()
    stats.runtime_ms = (time.perf_counter() - t0) * 1000
    stats.success = success
    if success:
        stats.solution_bulbs = [v for v, val in assignment.items() if val == 1]
        stats.message = "Solved"
        record("done", reason="valid solution found")
    else:
        if elapsed() > time_limit_s:
            stats.message = "Time limit exceeded"
        elif stats.nodes >= node_limit:
            stats.message = "Node limit exceeded"
        else:
            stats.message = "No solution / search exhausted"
        # Always keep a concluding explanation step for demos
        if record_steps:
            stats.steps.append(
                {
                    "event": "exhausted",
                    "reason": (
                        "Every possible bulb/empty assignment led to a contradiction "
                        "(visibility, clue count, empty domain, or unlit cells). "
                        "Therefore this CSP has no solution."
                    ),
                    "nodes": stats.nodes,
                    "backtracks": stats.backtracks,
                    "message": stats.message,
                }
            )
    return stats


def solve_all_methods(
    board: Board,
    methods: Optional[List[str]] = None,
    **kwargs,
) -> Dict[str, SolveStats]:
    methods = methods or list(SOLVER_CONFIGS.keys())
    return {m: solve(board, method=m, **kwargs) for m in methods}
