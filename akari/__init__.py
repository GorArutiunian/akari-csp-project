"""Akari CSP package for CS246."""

from .board import Board, Cell
from .solvers import SOLVERS, solve

__all__ = ["Board", "Cell", "SOLVERS", "solve"]
__version__ = "1.0.0"
