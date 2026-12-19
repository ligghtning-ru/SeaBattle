from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
import random

from seabattle.core import Board, BoardView, CellState, Coord, place_fleet_randomly

Heatmap = list[list[float]]


class BotDifficulty(str, Enum):
    EASY = "easy"
    CLASSIC_V1 = "classic_v1"
    MEDIUM = "medium"
    HARD = "hard"


def normalize_heatmap(heatmap: Heatmap) -> Heatmap:
    peak = max((val for row in heatmap for val in row), default=0.0)
    if peak <= 0.0:
        return [[0.0 for _ in row] for row in heatmap]
    return [[val / peak for val in row] for row in heatmap]


def sunk_perimeter_coords(view: BoardView) -> set[tuple[int, int]]:
    size = view.size
    blocked: set[tuple[int, int]] = set()
    for ship_cells in view.sunk_ships:
        occupied = {(c.row, c.col) for c in ship_cells}
        for cell in ship_cells:
            r_min = cell.row - 1 if cell.row > 0 else 0
            r_max = cell.row + 2 if cell.row + 2 < size else size
            c_min = cell.col - 1 if cell.col > 0 else 0
            c_max = cell.col + 2 if cell.col + 2 < size else size
            for rr in range(r_min, r_max):
                for cc in range(c_min, c_max):
                    if (rr, cc) not in occupied:
                        blocked.add((rr, cc))
    return blocked


def open_cell_grid(view: BoardView) -> list[list[bool]]:
    size = view.size
    cells = view.cells
    unknown = CellState.UNKNOWN
    perimeter = sunk_perimeter_coords(view)
    return [
        [cells[r][c] is unknown and (r, c) not in perimeter for c in range(size)]
        for r in range(size)
    ]


class BotStrategy(ABC):
    name: str
    difficulty: BotDifficulty

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng if rng is not None else random.Random()

    def reset(self) -> None:
        pass

    @abstractmethod
    def compute_heatmap(self, view: BoardView) -> Heatmap:
        raise NotImplementedError

    @abstractmethod
    def choose_shot(self, view: BoardView) -> Coord:
        raise NotImplementedError

    def place_fleet(self, board: Board) -> None:
        place_fleet_randomly(board, rng=self._rng)
