import pytest

from seabattle.core import (
    Board,
    CellState,
    Coord,
    Orientation,
    ShotOutcome,
    place_fleet_randomly,
)


def test_place_ship_horizontal_and_vertical() -> None:
    board = Board()
    h_ship = board.place_ship(4, Coord(0, 0), Orientation.HORIZONTAL)
    v_ship = board.place_ship(3, Coord(2, 0), Orientation.VERTICAL)

    assert h_ship.cells == (Coord(0, 0), Coord(0, 1), Coord(0, 2), Coord(0, 3))
    assert v_ship.cells == (Coord(2, 0), Coord(3, 0), Coord(4, 0))
    assert board.ship_at(Coord(0, 3)) is h_ship
    assert board.ship_at(Coord(4, 0)) is v_ship
    assert board.ship_at(Coord(1, 0)) is None


def test_place_ship_rejects_out_of_bounds_overlap_and_adjacency() -> None:
    board = Board()
    assert not board.can_place_ship(4, Coord(0, 7), Orientation.HORIZONTAL)
    assert not board.can_place_ship(4, Coord(7, 0), Orientation.VERTICAL)
    assert not board.can_place_ship(0, Coord(0, 0), Orientation.HORIZONTAL)
    assert board.can_place_ship(4, Coord(0, 6), Orientation.HORIZONTAL)
    assert board.can_place_ship(4, Coord(6, 0), Orientation.VERTICAL)

    board.place_ship(3, Coord(4, 4), Orientation.HORIZONTAL)

    with pytest.raises(ValueError):
        board.place_ship(2, Coord(4, 5), Orientation.VERTICAL)

    with pytest.raises(ValueError):
        board.place_ship(2, Coord(5, 4), Orientation.HORIZONTAL)

    with pytest.raises(ValueError):
        board.place_ship(1, Coord(3, 3), Orientation.HORIZONTAL)

    with pytest.raises(ValueError):
        board.place_ship(1, Coord(5, 7), Orientation.HORIZONTAL)

    assert board.can_place_ship(1, Coord(2, 4), Orientation.HORIZONTAL)


def test_fleet_quota_and_remove_ship() -> None:
    board = Board(size=6, fleet_spec=(2, 1))
    ship = board.place_ship(2, Coord(0, 0), Orientation.HORIZONTAL)

    with pytest.raises(ValueError):
        board.place_ship(2, Coord(3, 0), Orientation.HORIZONTAL)

    with pytest.raises(ValueError):
        board.place_ship(3, Coord(3, 0), Orientation.HORIZONTAL)

    assert not board.is_fleet_complete
    board.place_ship(1, Coord(5, 5), Orientation.HORIZONTAL)
    assert board.is_fleet_complete

    removed = board.remove_ship_at(Coord(0, 1))
    assert removed is ship
    assert not board.is_fleet_complete
    assert board.ship_at(Coord(0, 0)) is None
    assert board.ship_at(Coord(0, 1)) is None
    assert board.remove_ship_at(Coord(0, 0)) is None


def test_combat_miss_hit_already_shot_and_out_of_bounds() -> None:
    board = Board()
    board.place_ship(2, Coord(2, 2), Orientation.HORIZONTAL)

    assert board.receive_shot(Coord(-1, 0)) == (ShotOutcome.OUT_OF_BOUNDS, None, ())
    assert board.receive_shot(Coord(10, 0)) == (ShotOutcome.OUT_OF_BOUNDS, None, ())
    assert board.receive_shot(Coord(0, 0)) == (ShotOutcome.MISS, None, ())
    assert board.receive_shot(Coord(0, 0)) == (ShotOutcome.ALREADY_SHOT, None, ())

    outcome, ship, revealed = board.receive_shot(Coord(2, 2))
    assert outcome is ShotOutcome.HIT
    assert ship is not None and not ship.is_sunk
    assert revealed == ()
    assert board.receive_shot(Coord(2, 2)) == (ShotOutcome.ALREADY_SHOT, None, ())
    assert board.fired_shots_count == 2


def test_sinking_interior_ship_reveals_perimeter_without_counting_as_fired() -> None:
    board = Board(auto_reveal_perimeter=True)
    ship = board.place_ship(2, Coord(4, 4), Orientation.HORIZONTAL)

    board.receive_shot(Coord(4, 4))
    outcome, sunk_ship, revealed = board.receive_shot(Coord(4, 5))

    assert outcome is ShotOutcome.SUNK
    assert sunk_ship is ship
    assert ship.is_sunk
    assert len(revealed) == 10
    assert set(revealed) == ship.perimeter(board.size)
    assert board.fired_shots_count == 2

    for cell in revealed:
        assert board.cell_state(cell, reveal_ships=True) is CellState.MISS
        assert board.receive_shot(cell) == (ShotOutcome.ALREADY_SHOT, None, ())

    for cell in ship.cells:
        assert board.cell_state(cell, reveal_ships=False) is CellState.SUNK


def test_sinking_corner_ship_only_reveals_in_bounds_perimeter() -> None:
    board = Board(auto_reveal_perimeter=True)
    board.place_ship(2, Coord(0, 0), Orientation.HORIZONTAL)

    board.receive_shot(Coord(0, 0))
    outcome, _, revealed = board.receive_shot(Coord(0, 1))

    assert outcome is ShotOutcome.SUNK
    assert set(revealed) == {
        Coord(0, 2),
        Coord(1, 0),
        Coord(1, 1),
        Coord(1, 2),
    }


def test_default_board_does_not_auto_reveal_perimeter_around_sunk_ship() -> None:
    board = Board()
    ship = board.place_ship(2, Coord(4, 4), Orientation.HORIZONTAL)

    board.receive_shot(Coord(4, 4))
    outcome, sunk_ship, revealed = board.receive_shot(Coord(4, 5))

    assert outcome is ShotOutcome.SUNK
    assert sunk_ship is ship
    assert revealed == ()

    for cell in ship.perimeter(board.size):
        assert board.cell_state(cell, reveal_ships=False) is CellState.UNKNOWN

    miss_outcome, _, _ = board.receive_shot(Coord(4, 3))
    assert miss_outcome is ShotOutcome.MISS


def test_public_view_and_serialization_respect_fog_of_war() -> None:
    board = Board()
    place_fleet_randomly(board)
    target_ship = board.ships[0]
    first_cell = target_ship.cells[0]

    board.receive_shot(first_cell)
    view = board.public_view()

    for r in range(board.size):
        for c in range(board.size):
            assert view.state_at(Coord(r, c)) is not CellState.SHIP
            assert view.state_at(Coord(r, c)) is not CellState.WATER

    if target_ship.length > 1:
        assert view.unresolved_hits() == (first_cell,)
        assert view.state_at(target_ship.cells[1]) is CellState.UNKNOWN
    else:
        assert view.unresolved_hits() == ()

    for cell in target_ship.cells[1:]:
        board.receive_shot(cell)

    after_sink = board.public_view()
    assert after_sink.unresolved_hits() == ()
    assert after_sink.sunk_ships == (target_ship.cells,)
    assert len(after_sink.remaining_lengths) == len(board.fleet_spec) - 1

    hidden_dict = board.to_dict(reveal_ships=False)
    assert "ships" not in hidden_dict
    assert len(hidden_dict["sunk_ships"]) == 1
    assert all(
        cell not in (CellState.SHIP.value, CellState.WATER.value)
        for row in hidden_dict["cells"]
        for cell in row
    )

    revealed_dict = board.to_dict(reveal_ships=True)
    assert "ships" in revealed_dict
    assert len(revealed_dict["ships"]) == len(board.fleet_spec)
