from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

BOARD_SIZE = 10
FLEET_SPEC: tuple[int, ...] = (4, 3, 3, 2, 2, 2, 1, 1, 1, 1)
COL_LABELS = "ABCDEFGHIJ"


class Orientation(str, Enum):
    HORIZONTAL = "horizontal"
    VERTICAL = "vertical"

    def toggled(self) -> Orientation:
        return Orientation.VERTICAL if self is Orientation.HORIZONTAL else Orientation.HORIZONTAL


class CellState(str, Enum):
    UNKNOWN = "unknown"
    WATER = "water"
    SHIP = "ship"
    MISS = "miss"
    HIT = "hit"
    SUNK = "sunk"


class ShotOutcome(str, Enum):
    MISS = "miss"
    HIT = "hit"
    SUNK = "sunk"
    ALREADY_SHOT = "already_shot"
    OUT_OF_BOUNDS = "out_of_bounds"


class PlayerId(str, Enum):
    PLAYER_ONE = "player_one"
    PLAYER_TWO = "player_two"

    def opponent(self) -> PlayerId:
        return PlayerId.PLAYER_TWO if self is PlayerId.PLAYER_ONE else PlayerId.PLAYER_ONE


class GamePhase(str, Enum):
    SETUP = "setup"
    PLAYING = "playing"
    FINISHED = "finished"


@dataclass(frozen=True, slots=True)
class Coord:
    row: int
    col: int

    def in_bounds(self, size: int = BOARD_SIZE) -> bool:
        return 0 <= self.row < size and 0 <= self.col < size

    def neighbors(self, include_diagonals: bool = True, size: int = BOARD_SIZE) -> tuple[Coord, ...]:
        if include_diagonals:
            offsets = (
                (-1, -1), (-1, 0), (-1, 1),
                (0, -1),           (0, 1),
                (1, -1),  (1, 0),  (1, 1),
            )
        else:
            offsets = ((-1, 0), (1, 0), (0, -1), (0, 1))
        result: list[Coord] = []
        for dr, dc in offsets:
            candidate = Coord(self.row + dr, self.col + dc)
            if candidate.in_bounds(size):
                result.append(candidate)
        return tuple(result)

    def to_label(self) -> str:
        if 0 <= self.col < len(COL_LABELS):
            return f"{COL_LABELS[self.col]}{self.row + 1}"
        return f"({self.row},{self.col})"

    def to_dict(self) -> dict[str, int]:
        return {"row": self.row, "col": self.col}


@dataclass(slots=True)
class Ship:
    length: int
    origin: Coord
    orientation: Orientation
    hits: set[Coord] = field(default_factory=set)

    @property
    def cells(self) -> tuple[Coord, ...]:
        if self.orientation is Orientation.HORIZONTAL:
            return tuple(Coord(self.origin.row, self.origin.col + i) for i in range(self.length))
        return tuple(Coord(self.origin.row + i, self.origin.col) for i in range(self.length))

    @property
    def is_sunk(self) -> bool:
        return len(self.hits) >= self.length

    def occupies(self, coord: Coord) -> bool:
        return coord in self.cells

    def register_hit(self, coord: Coord) -> bool:
        if coord in self.cells and coord not in self.hits:
            self.hits.add(coord)
            return True
        return False

    def perimeter(self, size: int = BOARD_SIZE) -> set[Coord]:
        occupied = set(self.cells)
        border: set[Coord] = set()
        for cell in occupied:
            for neighbor in cell.neighbors(include_diagonals=True, size=size):
                if neighbor not in occupied:
                    border.add(neighbor)
        return border

    def to_dict(self) -> dict[str, object]:
        sorted_hits = sorted(self.hits, key=lambda c: (c.row, c.col))
        return {
            "length": self.length,
            "origin": self.origin.to_dict(),
            "orientation": self.orientation.value,
            "hits": [c.to_dict() for c in sorted_hits],
            "is_sunk": self.is_sunk,
        }


@dataclass(frozen=True, slots=True)
class ShotRecord:
    turn: int
    shooter: PlayerId
    coord: Coord
    outcome: ShotOutcome
    sunk_ship: Ship | None = None
    revealed_misses: tuple[Coord, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "turn": self.turn,
            "shooter": self.shooter.value,
            "coord": self.coord.to_dict(),
            "label": self.coord.to_label(),
            "outcome": self.outcome.value,
            "sunk_length": self.sunk_ship.length if self.sunk_ship is not None else None,
            "revealed_misses": [c.to_dict() for c in self.revealed_misses],
        }


@dataclass(frozen=True, slots=True)
class BoardView:
    size: int
    cells: tuple[tuple[CellState, ...], ...]
    remaining_lengths: tuple[int, ...]
    sunk_ships: tuple[tuple[Coord, ...], ...]

    def state_at(self, coord: Coord) -> CellState:
        return self.cells[coord.row][coord.col]

    def unresolved_hits(self) -> tuple[Coord, ...]:
        return tuple(
            Coord(r, c)
            for r in range(self.size)
            for c in range(self.size)
            if self.cells[r][c] is CellState.HIT
        )

    def unknown_cells(self) -> tuple[Coord, ...]:
        return tuple(
            Coord(r, c)
            for r in range(self.size)
            for c in range(self.size)
            if self.cells[r][c] is CellState.UNKNOWN
        )
