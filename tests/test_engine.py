import pytest

from seabattle.core import (
    Coord,
    GameEngine,
    GamePhase,
    Orientation,
    PlayerId,
    ShotOutcome,
)


def _setup_simple_engine(extra_turn_on_hit: bool = True) -> GameEngine:
    engine = GameEngine(size=5, fleet_spec=(2, 1), extra_turn_on_hit=extra_turn_on_hit)
    p1 = engine.board_for(PlayerId.PLAYER_ONE)
    p2 = engine.board_for(PlayerId.PLAYER_TWO)
    p1.place_ship(2, Coord(0, 0), Orientation.HORIZONTAL)
    p1.place_ship(1, Coord(4, 4), Orientation.HORIZONTAL)
    p2.place_ship(2, Coord(1, 1), Orientation.VERTICAL)
    p2.place_ship(1, Coord(4, 0), Orientation.HORIZONTAL)
    return engine


def test_start_game_requires_complete_fleets() -> None:
    engine = GameEngine(size=5, fleet_spec=(2, 1))
    engine.board_for(PlayerId.PLAYER_ONE).place_ship(2, Coord(0, 0), Orientation.HORIZONTAL)

    with pytest.raises(ValueError):
        engine.start_game()

    assert engine.phase is GamePhase.SETUP


def test_fire_guards_phase_and_turn() -> None:
    engine = _setup_simple_engine()

    with pytest.raises(RuntimeError):
        engine.fire(PlayerId.PLAYER_ONE, Coord(0, 0))

    engine.start_game(starting_player=PlayerId.PLAYER_ONE)

    with pytest.raises(ValueError):
        engine.fire(PlayerId.PLAYER_TWO, Coord(0, 0))


def test_extra_turn_on_hit_and_sink_and_pass_on_miss() -> None:
    engine = _setup_simple_engine(extra_turn_on_hit=True)
    engine.start_game()

    hit = engine.fire(PlayerId.PLAYER_ONE, Coord(1, 1))
    assert hit.outcome is ShotOutcome.HIT
    assert engine.current_turn is PlayerId.PLAYER_ONE

    sunk = engine.fire(PlayerId.PLAYER_ONE, Coord(2, 1))
    assert sunk.outcome is ShotOutcome.SUNK
    assert sunk.sunk_ship is not None and sunk.sunk_ship.length == 2
    assert engine.current_turn is PlayerId.PLAYER_ONE

    miss = engine.fire(PlayerId.PLAYER_ONE, Coord(4, 4))
    assert miss.outcome is ShotOutcome.MISS
    assert engine.current_turn is PlayerId.PLAYER_TWO


def test_turn_passes_on_hit_when_extra_turn_disabled() -> None:
    engine = _setup_simple_engine(extra_turn_on_hit=False)
    engine.start_game()

    hit = engine.fire(PlayerId.PLAYER_ONE, Coord(1, 1))
    assert hit.outcome is ShotOutcome.HIT
    assert engine.current_turn is PlayerId.PLAYER_TWO


def test_duplicate_and_out_of_bounds_shots_do_not_advance_turn_or_history() -> None:
    engine = _setup_simple_engine()
    engine.start_game()

    engine.fire(PlayerId.PLAYER_ONE, Coord(1, 1))
    assert engine.turn_count == 1
    assert engine.current_turn is PlayerId.PLAYER_ONE

    dup = engine.fire(PlayerId.PLAYER_ONE, Coord(1, 1))
    oob = engine.fire(PlayerId.PLAYER_ONE, Coord(9, 9))

    assert dup.outcome is ShotOutcome.ALREADY_SHOT
    assert oob.outcome is ShotOutcome.OUT_OF_BOUNDS
    assert engine.turn_count == 1
    assert engine.current_turn is PlayerId.PLAYER_ONE


def test_victory_transitions_to_finished_and_reveals_both_boards() -> None:
    engine = _setup_simple_engine()
    engine.start_game()

    before = engine.to_dict(viewer=PlayerId.PLAYER_ONE)
    assert "ships" in before["boards"]["player_one"]
    assert "ships" not in before["boards"]["player_two"]

    engine.fire(PlayerId.PLAYER_ONE, Coord(1, 1))
    engine.fire(PlayerId.PLAYER_ONE, Coord(2, 1))
    engine.fire(PlayerId.PLAYER_ONE, Coord(4, 0))

    assert engine.phase is GamePhase.FINISHED
    assert engine.winner is PlayerId.PLAYER_ONE

    with pytest.raises(RuntimeError):
        engine.fire(PlayerId.PLAYER_ONE, Coord(0, 0))

    after = engine.to_dict(viewer=PlayerId.PLAYER_ONE)
    assert after["winner"] == PlayerId.PLAYER_ONE.value
    assert "ships" in after["boards"]["player_one"]
    assert "ships" in after["boards"]["player_two"]

    engine.reset()
    assert engine.phase is GamePhase.SETUP
    assert engine.winner is None
    assert engine.turn_count == 0
    assert not engine.board_for(PlayerId.PLAYER_ONE).is_fleet_complete
