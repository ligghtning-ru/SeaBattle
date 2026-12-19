from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
import random

from seabattle.core import Board, BoardView, Coord, place_fleet_randomly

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
