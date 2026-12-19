import pygame
import pytest

from seabattle.ai import BotDifficulty
from seabattle.core import Coord, GamePhase, Orientation, PlayerId, ShotOutcome
from seabattle.ui import SeaBattleApp
from seabattle.ui.theme import CELL_SIZE, ENEMY_GRID_RECT, PLAYER_GRID_RECT


def _cell_center(grid_rect: pygame.Rect, coord: Coord) -> tuple[int, int]:
    return (
        grid_rect.x + coord.col * CELL_SIZE + CELL_SIZE // 2,
        grid_rect.y + coord.row * CELL_SIZE + CELL_SIZE // 2,
    )


@pytest.fixture
def headless_app(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    app = SeaBattleApp()
    yield app
    pygame.quit()


def test_ui_setup_manual_placement_rotation_and_pickup(headless_app: SeaBattleApp) -> None:
    app = headless_app
    app.render()

    assert app.engine.phase is GamePhase.SETUP
    assert app.selected_length == 4
    assert app.placement_orientation is Orientation.HORIZONTAL

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    assert app.placement_orientation is Orientation.VERTICAL

    app.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=_cell_center(PLAYER_GRID_RECT, Coord(0, 0)))
    )
    assert app.placement_orientation is Orientation.HORIZONTAL

    click_pos = _cell_center(PLAYER_GRID_RECT, Coord(1, 1))
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=click_pos))
    assert app.remaining_to_place()[4] == 0
    assert app.selected_length == 3
    app.mouse_pos = click_pos
    app.render()

    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=click_pos))
    assert app.remaining_to_place()[4] == 1
    assert app.selected_length == 4


def test_ui_tactical_setup_launch_fire_and_bot_turn(headless_app: SeaBattleApp) -> None:
    app = headless_app
    assert not app.start_battle()

    app.place_tactical_player_fleet()
    assert app.start_battle()
    assert app.engine.phase is GamePhase.PLAYING
    assert app.engine.board_for(PlayerId.PLAYER_TWO).is_fleet_complete

    enemy_board = app.engine.board_for(PlayerId.PLAYER_TWO)
    miss_coord = next(
        Coord(r, c)
        for r in range(10)
        for c in range(10)
        if enemy_board.ship_at(Coord(r, c)) is None
    )
    app.mouse_pos = _cell_center(ENEMY_GRID_RECT, miss_coord)
    record = app.fire_player_shot(miss_coord)
    assert record is not None and record.outcome is ShotOutcome.MISS
    assert app.engine.current_turn is PlayerId.PLAYER_TWO

    blocked = app.fire_player_shot(Coord(0, 0))
    assert blocked is None

    app.update(0.5)
    assert app.last_bot_shot is not None
    app.render()


def test_ui_difficulty_switch_sound_toggle_and_full_finish(headless_app: SeaBattleApp) -> None:
    app = headless_app
    for difficulty in (
        BotDifficulty.EASY,
        BotDifficulty.CLASSIC_V1,
        BotDifficulty.MEDIUM,
        BotDifficulty.HARD,
    ):
        app.set_difficulty(difficulty)
        assert app.difficulty is difficulty

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m))
    assert app.sound.muted

    app.place_random_player_fleet()
    assert app.start_battle()

    enemy_board = app.engine.board_for(PlayerId.PLAYER_TWO)
    for ship in list(enemy_board.ships):
        for cell in ship.cells:
            if app.engine.phase is GamePhase.FINISHED:
                break
            app.fire_player_shot(cell)

    assert app.engine.phase is GamePhase.FINISHED
    assert app.engine.winner is PlayerId.PLAYER_ONE
    app.update(0.2)
    app.render()

    app.new_game()
    assert app.engine.phase is GamePhase.SETUP
    assert app.engine.turn_count == 0
    assert app.remaining_to_place()[4] == 1
