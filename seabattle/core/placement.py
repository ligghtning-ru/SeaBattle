from __future__ import annotations

import random

from .board import Board
from .models import Coord, Orientation


def place_fleet_randomly(
    board: Board,
    rng: random.Random | None = None,
    max_attempts: int = 200,
) -> None:
    generator = rng if rng is not None else random.Random()
    lengths = sorted(board.fleet_spec, reverse=True)
    orientations = (Orientation.HORIZONTAL, Orientation.VERTICAL)

    for _ in range(max_attempts):
        board.clear()
        placed_all = True
        for length in lengths:
            placed = False
            for _ in range(60):
                origin = Coord(generator.randrange(board.size), generator.randrange(board.size))
                orientation = generator.choice(orientations)
                if board.can_place_ship(length, origin, orientation):
                    board.place_ship(length, origin, orientation)
                    placed = True
                    break
            if not placed:
                valid = [
                    (Coord(r, c), orientation)
                    for r in range(board.size)
                    for c in range(board.size)
                    for orientation in orientations
                    if board.can_place_ship(length, Coord(r, c), orientation)
                ]
                if not valid:
                    placed_all = False
                    break
                origin, orientation = generator.choice(valid)
                board.place_ship(length, origin, orientation)
        if placed_all:
            return

    board.clear()
    raise RuntimeError("Failed to place fleet")
