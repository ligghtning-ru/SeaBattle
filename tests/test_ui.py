import pygame
import pytest

from seabattle.ai import BotDifficulty
from seabattle.core import CellState, Coord, GamePhase, PlayerId, ShotOutcome
from seabattle.ui import SeaBattleApp
from seabattle.ui.app import BOT_THINK_RANGE, ScreenMode
from seabattle.ui.theme import (
    BASE_HEIGHT,
    BASE_WIDTH,
    CELL_SIZE,
    ENEMY_GRID_RECT,
    PLAYER_GRID_RECT,
    Direction,
)


def _cell_center_canvas(grid_rect: pygame.Rect, coord: Coord) -> tuple[int, int]:
    return (
        grid_rect.x + coord.col * CELL_SIZE + CELL_SIZE // 2,
        grid_rect.y + coord.row * CELL_SIZE + CELL_SIZE // 2,
    )


def _canvas_to_window(app: SeaBattleApp, pos: tuple[int, int]) -> tuple[int, int]:
    scale, offset_x, offset_y, _, _ = app._viewport()
    return (int(pos[0] * scale + offset_x), int(pos[1] * scale + offset_y))


@pytest.fixture
def headless_app(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    app = SeaBattleApp()
    yield app
    pygame.quit()


def test_ui_menu_to_setup_and_4way_rotation(headless_app: SeaBattleApp) -> None:
    app = headless_app
    assert app.screen_mode is ScreenMode.MENU
    app.render()

    assert app.set_difficulty(BotDifficulty.MEDIUM)
    assert app.difficulty is BotDifficulty.MEDIUM
    app.enter_setup()
    assert app.screen_mode is ScreenMode.GAME
    assert app.engine.phase is GamePhase.SETUP
    assert app.placement_direction is Direction.RIGHT

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    assert app.placement_direction is Direction.DOWN

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    assert app.placement_direction is Direction.LEFT

    left_anchor_canvas = _cell_center_canvas(PLAYER_GRID_RECT, Coord(0, 9))
    left_anchor_win = _canvas_to_window(app, left_anchor_canvas)
    app.mouse_pos = left_anchor_canvas
    app.render()
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=left_anchor_win))

    p1_board = app.engine.board_for(PlayerId.PLAYER_ONE)
    placed_4 = p1_board.ship_at(Coord(0, 9))
    assert placed_4 is not None
    assert placed_4.cells == (Coord(0, 6), Coord(0, 7), Coord(0, 8), Coord(0, 9))
    assert app.selected_length == 3

    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=left_anchor_win))
    assert app.placement_direction is Direction.UP

    up_anchor_canvas = _cell_center_canvas(PLAYER_GRID_RECT, Coord(9, 5))
    app.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=_canvas_to_window(app, up_anchor_canvas))
    )
    placed_3 = p1_board.ship_at(Coord(9, 5))
    assert placed_3 is not None
    assert placed_3.cells == (Coord(7, 5), Coord(8, 5), Coord(9, 5))

    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=left_anchor_win))
    assert p1_board.ship_at(Coord(0, 9)) is None
    assert app.selected_length == 4


def test_ui_difficulty_locked_and_no_perimeter_hints_for_player(headless_app: SeaBattleApp) -> None:
    app = headless_app
    app.set_difficulty(BotDifficulty.HARD)
    app.enter_setup()
    app.place_smart_player_fleet()
    assert app.start_battle()

    assert not app.set_difficulty(BotDifficulty.EASY)
    assert app.difficulty is BotDifficulty.HARD

    enemy_board = app.engine.board_for(PlayerId.PLAYER_TWO)
    target_ship = next(s for s in enemy_board.ships if s.length == 1)
    sunk_record = app.fire_player_shot(target_ship.origin)
    assert sunk_record is not None and sunk_record.outcome is ShotOutcome.SUNK
    assert sunk_record.revealed_misses == ()

    neighbor = target_ship.origin.neighbors(include_diagonals=True, size=10)[0]
    assert enemy_board.cell_state(neighbor, reveal_ships=False) is CellState.UNKNOWN

    miss_record = app.fire_player_shot(neighbor)
    assert miss_record is not None and miss_record.outcome is ShotOutcome.MISS
    assert app.engine.current_turn is PlayerId.PLAYER_TWO

    assert app.fire_player_shot(Coord(0, 0)) is None
    app.update(2.0)
    assert app.last_bot_shot is not None
    app.render()


def test_ui_bot_think_delay_scales_with_difficulty(headless_app: SeaBattleApp) -> None:
    order = (
        BotDifficulty.EASY,
        BotDifficulty.CLASSIC_V1,
        BotDifficulty.MEDIUM,
        BotDifficulty.HARD,
    )
    for prev_diff, next_diff in zip(order, order[1:]):
        assert BOT_THINK_RANGE[prev_diff][0] < BOT_THINK_RANGE[next_diff][0]
        assert BOT_THINK_RANGE[prev_diff][1] < BOT_THINK_RANGE[next_diff][1]

    app = headless_app
    app.set_difficulty(BotDifficulty.HARD)
    app.enter_setup()
    app.place_smart_player_fleet()
    assert app.start_battle()

    enemy_board = app.engine.board_for(PlayerId.PLAYER_TWO)
    miss_coord = next(
        Coord(r, c)
        for r in range(10)
        for c in range(10)
        if enemy_board.ship_at(Coord(r, c)) is None
    )
    record = app.fire_player_shot(miss_coord)
    assert record is not None and record.outcome is ShotOutcome.MISS

    lo, hi = BOT_THINK_RANGE[BotDifficulty.HARD]
    assert lo <= app.bot_timer <= hi

    app.update(0.5)
    assert app.last_bot_shot is None
    app.render()

    app.update(1.5)
    assert app.last_bot_shot is not None


def test_ui_resize_fullscreen_and_finish_flow(headless_app: SeaBattleApp) -> None:
    app = headless_app
    app.handle_event(pygame.event.Event(pygame.VIDEORESIZE, w=1600, h=900))
    mapped = app.window_to_canvas(_canvas_to_window(app, (BASE_WIDTH // 2, BASE_HEIGHT // 2)))
    assert abs(mapped[0] - BASE_WIDTH // 2) <= 2
    assert abs(mapped[1] - BASE_HEIGHT // 2) <= 2

    app.toggle_fullscreen()
    app.toggle_fullscreen()

    app.enter_setup()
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
    app.update(0.25)
    app.render()

    app.return_to_menu()
    assert app.screen_mode is ScreenMode.MENU
    app.render()


def test_ui_heatmap_toggle_and_render(headless_app: SeaBattleApp) -> None:
    app = headless_app
    app.set_difficulty(BotDifficulty.HARD)
    app.enter_setup()
    app.place_smart_player_fleet()
    assert app.start_battle()
    assert not app.show_heatmap
    assert app.current_bot_heatmap() is None

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_h))
    assert not app.show_heatmap
    assert app.current_bot_heatmap() is None

    enemy_board = app.engine.board_for(PlayerId.PLAYER_TWO)
    miss_coord = next(
        Coord(r, c)
        for r in range(10)
        for c in range(10)
        if enemy_board.ship_at(Coord(r, c)) is None
    )
    app.fire_player_shot(miss_coord)
    app.update(2.0)

    while app.engine.current_turn is PlayerId.PLAYER_TWO and app.engine.phase is GamePhase.PLAYING:
        app.update(2.0)

    for ship in list(enemy_board.ships):
        for cell in ship.cells:
            if app.engine.phase is GamePhase.FINISHED:
                break
            app.fire_player_shot(cell)

    assert app.engine.phase is GamePhase.FINISHED
    assert not app.review_active
    assert app.enter_review()
    assert app.review_active
    assert app.show_heatmap
    assert app.review_step == 0

    heatmap = app.current_bot_heatmap()
    assert heatmap is not None
    assert len(heatmap) == 10 and all(len(row) == 10 for row in heatmap)
    assert any(val > 0.0 for row in heatmap for val in row)
    app.render()

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
    assert app.review_step == 1
    app.render()

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_END))
    assert app.review_step == len(app.engine.history)
    app.render()

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT))
    assert app.review_step == len(app.engine.history) - 1
    app.render()

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_h))
    assert not app.show_heatmap
    assert app.current_bot_heatmap() is None
    app.render()

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_h))
    assert app.show_heatmap
    assert app.current_bot_heatmap() is not None
    app.render()


def test_ui_arena_mode_duel_controls_and_heatmaps(headless_app: SeaBattleApp) -> None:
    app = headless_app
    app.enter_arena()
    assert app.screen_mode is ScreenMode.ARENA
    assert app.engine.phase is GamePhase.SETUP
    assert app.arena_diff_one is BotDifficulty.CLASSIC_V1
    assert app.arena_diff_two is BotDifficulty.HARD
    app.render()

    assert app.set_arena_bot(1, BotDifficulty.MEDIUM)
    assert app.arena_diff_one is BotDifficulty.MEDIUM
    assert app.set_arena_bot(1, BotDifficulty.CLASSIC_V1)
    assert app.start_arena_duel()
    assert app.engine.phase is GamePhase.PLAYING
    assert not app.set_arena_bot(1, BotDifficulty.EASY)

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    assert app.arena_paused
    stepped = app.step_arena_shot()
    assert stepped is not None
    assert app.engine.turn_count == 1

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_h))
    assert app.show_heatmap
    app.render()

    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    assert not app.arena_paused
    app.set_arena_speed(3)

    for _ in range(120):
        if app.engine.phase is GamePhase.FINISHED:
            break
        app.update(0.05)

    assert app.engine.phase is GamePhase.FINISHED
    assert sum(app.arena_wins) == 1
    app.render()

    app.rematch_arena()
    assert app.engine.phase is GamePhase.PLAYING
    assert sum(app.arena_wins) == 1
    app.render()
