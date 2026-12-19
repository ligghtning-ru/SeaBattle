from __future__ import annotations

from collections import Counter

from .models import (
    BOARD_SIZE,
    FLEET_SPEC,
    BoardView,
    CellState,
    Coord,
    Orientation,
    Ship,
    ShotOutcome,
)


class Board:
    def __init__(
        self,
        size: int = BOARD_SIZE,
        fleet_spec: tuple[int, ...] = FLEET_SPEC,
        auto_reveal_perimeter: bool = False,
    ) -> None:
        self.size = size
        self.fleet_spec = tuple(fleet_spec)
        self.auto_reveal_perimeter = auto_reveal_perimeter
        self._fleet_quota = Counter(self.fleet_spec)
        self._ships: list[Ship] = []
        self._ship_by_cell: dict[Coord, Ship] = {}
        self._shots: dict[Coord, ShotOutcome] = {}
        self._manual_shots: set[Coord] = set()

    @property
    def ships(self) -> tuple[Ship, ...]:
        return tuple(self._ships)

    @property
    def remaining_ships(self) -> tuple[Ship, ...]:
        return tuple(s for s in self._ships if not s.is_sunk)

    @property
    def remaining_ship_lengths(self) -> list[int]:
        return sorted((s.length for s in self._ships if not s.is_sunk), reverse=True)

    @property
    def sunk_ships(self) -> tuple[Ship, ...]:
        return tuple(s for s in self._ships if s.is_sunk)

    @property
    def all_sunk(self) -> bool:
        return bool(self._ships) and all(s.is_sunk for s in self._ships)

    @property
    def shots(self) -> dict[Coord, ShotOutcome]:
        return dict(self._shots)

    @property
    def fired_shots_count(self) -> int:
        return len(self._manual_shots)

    @property
    def is_fleet_complete(self) -> bool:
        return sorted(s.length for s in self._ships) == sorted(self.fleet_spec)

    def can_place_ship(
        self,
        length: int,
        origin: Coord,
        orientation: Orientation,
        ignore_ship: Ship | None = None,
    ) -> bool:
        if length < 1:
            return False
        candidate = Ship(length=length, origin=origin, orientation=orientation)
        for cell in candidate.cells:
            if not cell.in_bounds(self.size):
                return False
            occupant = self._ship_by_cell.get(cell)
            if occupant is not None and occupant is not ignore_ship:
                return False
            for neighbor in cell.neighbors(include_diagonals=True, size=self.size):
                neighbor_ship = self._ship_by_cell.get(neighbor)
                if neighbor_ship is not None and neighbor_ship is not ignore_ship:
                    return False
        return True

    def place_ship(self, length: int, origin: Coord, orientation: Orientation) -> Ship:
        placed_count = sum(1 for s in self._ships if s.length == length)
        if placed_count >= self._fleet_quota[length]:
            raise ValueError(f"Fleet quota exceeded for ship length {length}")
        if not self.can_place_ship(length, origin, orientation):
            raise ValueError(f"Cannot place ship of length {length} at {origin.to_label()}")
        ship = Ship(length=length, origin=origin, orientation=orientation)
        self._ships.append(ship)
        for cell in ship.cells:
            self._ship_by_cell[cell] = ship
        return ship

    def remove_ship_at(self, coord: Coord) -> Ship | None:
        ship = self._ship_by_cell.get(coord)
        if ship is None:
            return None
        self._ships.remove(ship)
        for cell in ship.cells:
            del self._ship_by_cell[cell]
        return ship

    def ship_at(self, coord: Coord) -> Ship | None:
        return self._ship_by_cell.get(coord)

    def clear(self) -> None:
        self._ships.clear()
        self._ship_by_cell.clear()
        self._shots.clear()
        self._manual_shots.clear()

    def receive_shot(self, coord: Coord) -> tuple[ShotOutcome, Ship | None, tuple[Coord, ...]]:
        if not coord.in_bounds(self.size):
            return (ShotOutcome.OUT_OF_BOUNDS, None, ())
        if coord in self._shots:
            return (ShotOutcome.ALREADY_SHOT, None, ())

        self._manual_shots.add(coord)
        ship = self._ship_by_cell.get(coord)
        if ship is None:
            self._shots[coord] = ShotOutcome.MISS
            return (ShotOutcome.MISS, None, ())

        ship.register_hit(coord)
        if ship.is_sunk:
            for cell in ship.cells:
                self._shots[cell] = ShotOutcome.SUNK
            revealed: tuple[Coord, ...] = ()
            if self.auto_reveal_perimeter:
                revealed = tuple(
                    sorted(
                        (c for c in ship.perimeter(self.size) if c not in self._shots),
                        key=lambda c: (c.row, c.col),
                    )
                )
                for cell in revealed:
                    self._shots[cell] = ShotOutcome.MISS
            return (ShotOutcome.SUNK, ship, revealed)

        self._shots[coord] = ShotOutcome.HIT
        return (ShotOutcome.HIT, ship, ())

    def cell_state(self, coord: Coord, *, reveal_ships: bool) -> CellState:
        shot = self._shots.get(coord)
        if shot is ShotOutcome.SUNK:
            return CellState.SUNK
        if shot is ShotOutcome.HIT:
            return CellState.HIT
        if shot is ShotOutcome.MISS:
            return CellState.MISS
        if reveal_ships:
            return CellState.SHIP if coord in self._ship_by_cell else CellState.WATER
        return CellState.UNKNOWN

    def grid(self, *, reveal_ships: bool) -> list[list[CellState]]:
        return [
            [self.cell_state(Coord(r, c), reveal_ships=reveal_ships) for c in range(self.size)]
            for r in range(self.size)
        ]

    def public_view(self) -> BoardView:
        cells = tuple(tuple(row) for row in self.grid(reveal_ships=False))
        sunk = tuple(s.cells for s in self._ships if s.is_sunk)
        return BoardView(
            size=self.size,
            cells=cells,
            remaining_lengths=tuple(self.remaining_ship_lengths),
            sunk_ships=sunk,
        )

    def to_dict(self, *, reveal_ships: bool) -> dict[str, object]:
        data: dict[str, object] = {
            "size": self.size,
            "cells": [[state.value for state in row] for row in self.grid(reveal_ships=reveal_ships)],
            "remaining_lengths": self.remaining_ship_lengths,
            "sunk_ships": [s.to_dict() for s in self._ships if s.is_sunk],
            "fired_shots_count": self.fired_shots_count,
            "all_sunk": self.all_sunk,
        }
        if reveal_ships:
            data["ships"] = [s.to_dict() for s in self._ships]
        return data
