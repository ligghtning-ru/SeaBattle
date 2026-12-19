from __future__ import annotations

import random

from seabattle.core import Board, place_fleet_randomly


def _score_layout(board: Board) -> float:
    center = (board.size - 1) / 2.0
    score = 0.0
    ships = board.ships
    for i, ship in enumerate(ships):
        if ship.length >= 2:
            distance_from_center = sum(abs(c.row - center) + abs(c.col - center) for c in ship.cells)
            score += ship.length * distance_from_center * 0.4
        min_dist = float("inf")
        for j, other in enumerate(ships):
            if i == j:
                continue
            for c1 in ship.cells:
                for c2 in other.cells:
                    dist = max(abs(c1.row - c2.row), abs(c1.col - c2.col))
                    if dist < min_dist:
                        min_dist = dist
        if min_dist < float("inf"):
            score += min_dist * 1.5
    return score


def place_fleet_tactically(
    board: Board,
    rng: random.Random | None = None,
    candidates: int = 24,
) -> None:
    generator = rng if rng is not None else random.Random()
    scored: list[tuple[float, Board]] = []
    for _ in range(max(1, candidates)):
        candidate = Board(board.size, board.fleet_spec)
        place_fleet_randomly(candidate, rng=generator)
        scored.append((_score_layout(candidate), candidate))

    scored.sort(key=lambda item: item[0], reverse=True)
    top_count = min(3, len(scored))
    _, chosen = generator.choice(scored[:top_count])

    board.clear()
    for ship in chosen.ships:
        board.place_ship(ship.length, ship.origin, ship.orientation)
