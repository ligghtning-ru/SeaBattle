import random

from seabattle.core import Board, place_fleet_randomly


def test_random_placement_produces_valid_complete_fleets() -> None:
    rng = random.Random(42)

    for _ in range(100):
        board = Board()
        place_fleet_randomly(board, rng=rng)

        assert board.is_fleet_complete
        occupied: set[tuple[int, int]] = set()
        for ship in board.ships:
            ship_cells = set(ship.cells)
            for cell in ship_cells:
                assert cell.in_bounds(board.size)
                assert (cell.row, cell.col) not in occupied
            for other in board.ships:
                if other is ship:
                    continue
                other_cells = set(other.cells)
                assert ship_cells.isdisjoint(other_cells)
                assert ship.perimeter(board.size).isdisjoint(other_cells)
            occupied.update((cell.row, cell.col) for cell in ship_cells)


def test_random_placement_is_deterministic_with_seed() -> None:
    first = Board()
    second = Board()

    place_fleet_randomly(first, rng=random.Random(12345))
    place_fleet_randomly(second, rng=random.Random(12345))

    first_layout = [(s.length, s.origin, s.orientation) for s in first.ships]
    second_layout = [(s.length, s.origin, s.orientation) for s in second.ships]
    assert first_layout == second_layout
