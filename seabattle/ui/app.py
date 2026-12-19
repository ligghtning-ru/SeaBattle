from __future__ import annotations

from collections import Counter
import ctypes
from enum import Enum
import os
import random
import sys

import pygame

from seabattle.ai import BotDifficulty, BotStrategy, create_bot, place_fleet_tactically
from seabattle.core import (
    Coord,
    GameEngine,
    GamePhase,
    Orientation,
    PlayerId,
    ShotOutcome,
    ShotRecord,
    place_fleet_randomly,
)

from .effects import EffectManager
from .renderer import DIFFICULTY_LABELS, DIFFICULTY_NOTES, NotebookRenderer
from .sound import SoundManager
from .theme import (
    BASE_HEIGHT,
    BASE_WIDTH,
    CELL_SIZE,
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    ENEMY_GRID_RECT,
    FPS,
    PLAYER_GRID_RECT,
    Direction,
    Palette,
    load_fonts,
)
from .widgets import InkButton


BOT_THINK_RANGE: dict[BotDifficulty, tuple[float, float]] = {
    BotDifficulty.EASY: (0.35, 0.60),
    BotDifficulty.CLASSIC_V1: (0.55, 0.90),
    BotDifficulty.MEDIUM: (0.75, 1.25),
    BotDifficulty.HARD: (1.05, 1.65),
}


class ScreenMode(str, Enum):
    MENU = "menu"
    GAME = "game"


class SeaBattleApp:
    def __init__(self) -> None:
        if sys.platform == "win32" and os.environ.get("SDL_VIDEODRIVER") != "dummy":
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass

        pygame.init()
        pygame.font.init()
        self.fullscreen = False
        self._windowed_size = (DEFAULT_WIDTH, DEFAULT_HEIGHT)
        self.screen = pygame.display.set_mode(self._windowed_size, pygame.RESIZABLE)
        pygame.display.set_caption("SeaBattle")
        self.canvas = pygame.Surface((BASE_WIDTH, BASE_HEIGHT))
        self.clock = pygame.time.Clock()
        self.fonts = load_fonts()
        self.renderer = NotebookRenderer(self.fonts)
        self.sound = SoundManager()
        self.effects = EffectManager()

        self.screen_mode = ScreenMode.MENU
        self.engine = GameEngine(auto_reveal_perimeter=False)
        self.difficulty = BotDifficulty.HARD
        self.bot: BotStrategy = create_bot(self.difficulty)
        self._think_rng = random.Random()
        self.selected_length: int | None = 4
        self.placement_direction = Direction.RIGHT
        self.bot_timer = 0.0
        self.last_player_shot: Coord | None = None
        self.last_bot_shot: Coord | None = None
        self.running = True
        self.mouse_pos: tuple[int, int] = (0, 0)

        self._menu_diff_buttons: dict[BotDifficulty, InkButton] = {
            BotDifficulty.EASY: InkButton(
                pygame.Rect(800, 186, 472, 68),
                DIFFICULTY_LABELS[BotDifficulty.EASY],
                sublabel=DIFFICULTY_NOTES[BotDifficulty.EASY],
                seed=11,
            ),
            BotDifficulty.CLASSIC_V1: InkButton(
                pygame.Rect(800, 272, 472, 68),
                DIFFICULTY_LABELS[BotDifficulty.CLASSIC_V1],
                sublabel=DIFFICULTY_NOTES[BotDifficulty.CLASSIC_V1],
                seed=22,
            ),
            BotDifficulty.MEDIUM: InkButton(
                pygame.Rect(800, 358, 472, 68),
                DIFFICULTY_LABELS[BotDifficulty.MEDIUM],
                sublabel=DIFFICULTY_NOTES[BotDifficulty.MEDIUM],
                seed=33,
            ),
            BotDifficulty.HARD: InkButton(
                pygame.Rect(800, 444, 472, 68),
                DIFFICULTY_LABELS[BotDifficulty.HARD],
                sublabel=DIFFICULTY_NOTES[BotDifficulty.HARD],
                seed=44,
            ),
        }
        self._menu_play_button = InkButton(
            pygame.Rect(800, 562, 224, 58),
            "Play",
            highlight=Palette.STICKY_GREEN,
            seed=55,
        )
        self._menu_quit_button = InkButton(
            pygame.Rect(1048, 562, 140, 58),
            "Quit",
            seed=66,
        )

        self._menu_button = InkButton(pygame.Rect(1042, 66, 72, 34), "Menu", seed=71)
        self._mute_button = InkButton(pygame.Rect(1122, 66, 80, 34), "Sound", seed=72)
        self._full_button = InkButton(pygame.Rect(1210, 66, 70, 34), "Full", seed=73)

        self._ship_buttons: dict[int, InkButton] = {
            4: InkButton(pygame.Rect(160, 656, 108, 58), "", ship_length=4, seed=81),
            3: InkButton(pygame.Rect(280, 656, 108, 58), "", ship_length=3, seed=82),
            2: InkButton(pygame.Rect(400, 656, 108, 58), "", ship_length=2, seed=83),
            1: InkButton(pygame.Rect(520, 656, 120, 58), "", ship_length=1, seed=84),
        }
        self._rotate_button = InkButton(
            pygame.Rect(160, 730, 130, 44),
            "Rotate",
            direction_icon=self.placement_direction,
            seed=85,
        )
        self._random_button = InkButton(pygame.Rect(302, 730, 108, 44), "Random", seed=86)
        self._smart_button = InkButton(pygame.Rect(422, 730, 102, 44), "Smart", seed=87)
        self._clear_button = InkButton(pygame.Rect(536, 730, 104, 44), "Clear", seed=88)
        self._start_button = InkButton(
            pygame.Rect(800, 728, 194, 48),
            "Start",
            highlight=Palette.STICKY_GREEN,
            seed=89,
        )
        self._again_button = InkButton(
            pygame.Rect(800, 724, 176, 48),
            "Play again",
            highlight=Palette.STICKY_GREEN,
            seed=91,
        )
        self._finish_menu_button = InkButton(
            pygame.Rect(994, 724, 130, 48),
            "Menu",
            seed=92,
        )

    def _viewport(self) -> tuple[float, int, int, int, int]:
        win_w, win_h = self.screen.get_size()
        if win_w <= 0 or win_h <= 0:
            return (1.0, 0, 0, BASE_WIDTH, BASE_HEIGHT)
        scale = min(win_w / BASE_WIDTH, win_h / BASE_HEIGHT)
        scaled_w = max(1, int(BASE_WIDTH * scale))
        scaled_h = max(1, int(BASE_HEIGHT * scale))
        offset_x = (win_w - scaled_w) // 2
        offset_y = (win_h - scaled_h) // 2
        return (scale, offset_x, offset_y, scaled_w, scaled_h)

    def window_to_canvas(self, pos: tuple[int, int]) -> tuple[int, int]:
        scale, offset_x, offset_y, _, _ = self._viewport()
        if scale <= 0.0:
            return pos
        cx = int((pos[0] - offset_x) / scale)
        cy = int((pos[1] - offset_y) / scale)
        return (cx, cy)

    def toggle_fullscreen(self) -> bool:
        try:
            if not self.fullscreen:
                self._windowed_size = self.screen.get_size()
                desktop_sizes = pygame.display.get_desktop_sizes() if hasattr(pygame.display, "get_desktop_sizes") else []
                size = desktop_sizes[0] if desktop_sizes else (0, 0)
                self.screen = pygame.display.set_mode(size, pygame.FULLSCREEN)
                self.fullscreen = True
            else:
                self.screen = pygame.display.set_mode(self._windowed_size, pygame.RESIZABLE)
                self.fullscreen = False
        except pygame.error:
            pass
        return self.fullscreen

    @staticmethod
    def coord_from_pixel(grid_rect: pygame.Rect, pos: tuple[int, int]) -> Coord | None:
        if not grid_rect.collidepoint(pos):
            return None
        col = (pos[0] - grid_rect.x) // CELL_SIZE
        row = (pos[1] - grid_rect.y) // CELL_SIZE
        if 0 <= row < 10 and 0 <= col < 10:
            return Coord(row, col)
        return None

    @staticmethod
    def _cell_rect(grid_rect: pygame.Rect, coord: Coord) -> pygame.Rect:
        return pygame.Rect(
            grid_rect.x + coord.col * CELL_SIZE,
            grid_rect.y + coord.row * CELL_SIZE,
            CELL_SIZE,
            CELL_SIZE,
        )

    def remaining_to_place(self) -> dict[int, int]:
        board = self.engine.board_for(PlayerId.PLAYER_ONE)
        quota = Counter(board.fleet_spec)
        placed = Counter(ship.length for ship in board.ships)
        return {length: max(0, quota[length] - placed[length]) for length in (4, 3, 2, 1)}

    def select_next_unplaced_length(self) -> None:
        remaining = self.remaining_to_place()
        if self.selected_length is not None and remaining.get(self.selected_length, 0) > 0:
            return
        for length in (4, 3, 2, 1):
            if remaining.get(length, 0) > 0:
                self.selected_length = length
                return
        self.selected_length = None

    def rotate_placement(self) -> Direction:
        self.placement_direction = self.placement_direction.clockwise()
        self.sound.play("click")
        return self.placement_direction

    def set_difficulty(self, difficulty: BotDifficulty) -> bool:
        if self.screen_mode is ScreenMode.GAME and self.engine.phase is not GamePhase.SETUP:
            return False
        if difficulty is not self.difficulty:
            self.difficulty = difficulty
            self.bot = create_bot(difficulty)
            self.sound.play("click")
        return True

    def enter_setup(self) -> None:
        self.engine.reset()
        self.bot = create_bot(self.difficulty)
        self.screen_mode = ScreenMode.GAME
        self.selected_length = 4
        self.placement_direction = Direction.RIGHT
        self.bot_timer = 0.0
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.sound.play("click")

    def return_to_menu(self) -> None:
        self.engine.reset()
        self.bot.reset()
        self.screen_mode = ScreenMode.MENU
        self.bot_timer = 0.0
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.sound.play("click")

    def place_random_player_fleet(self) -> None:
        if self.engine.phase is not GamePhase.SETUP:
            return
        place_fleet_randomly(self.engine.board_for(PlayerId.PLAYER_ONE))
        self.selected_length = None
        self.sound.play("place")

    def place_smart_player_fleet(self) -> None:
        if self.engine.phase is not GamePhase.SETUP:
            return
        place_fleet_tactically(self.engine.board_for(PlayerId.PLAYER_ONE))
        self.selected_length = None
        self.sound.play("place")

    def clear_player_fleet(self) -> None:
        if self.engine.phase is not GamePhase.SETUP:
            return
        self.engine.board_for(PlayerId.PLAYER_ONE).clear()
        self.selected_length = 4
        self.sound.play("click")

    def start_battle(self) -> bool:
        if self.screen_mode is not ScreenMode.GAME or self.engine.phase is not GamePhase.SETUP:
            return False
        player_board = self.engine.board_for(PlayerId.PLAYER_ONE)
        if not player_board.is_fleet_complete:
            return False
        enemy_board = self.engine.board_for(PlayerId.PLAYER_TWO)
        enemy_board.clear()
        self.bot = create_bot(self.difficulty)
        self.bot.place_fleet(enemy_board)
        self.engine.start_game(starting_player=PlayerId.PLAYER_ONE)
        self.bot_timer = 0.0
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.sound.play("place")
        return True

    def next_bot_delay(self, *, chain: bool = False) -> float:
        lo, hi = BOT_THINK_RANGE[self.difficulty]
        delay = self._think_rng.uniform(lo, hi)
        return delay * 0.72 if chain else delay

    def fire_player_shot(self, coord: Coord) -> ShotRecord | None:
        if self.screen_mode is not ScreenMode.GAME or self.engine.phase is not GamePhase.PLAYING:
            return None
        if self.engine.current_turn is not PlayerId.PLAYER_ONE:
            return None

        record = self.engine.fire(PlayerId.PLAYER_ONE, coord)
        if record.outcome in (ShotOutcome.ALREADY_SHOT, ShotOutcome.OUT_OF_BOUNDS):
            return None

        self.last_player_shot = coord
        self._trigger_shot_feedback(record, ENEMY_GRID_RECT)

        if self.engine.phase is GamePhase.FINISHED:
            self.sound.play("victory")
            self.bot_timer = 0.0
        elif self.engine.current_turn is PlayerId.PLAYER_TWO:
            self.bot_timer = self.next_bot_delay(chain=False)
        return record

    def execute_bot_shot(self) -> ShotRecord | None:
        if self.screen_mode is not ScreenMode.GAME or self.engine.phase is not GamePhase.PLAYING:
            return None
        if self.engine.current_turn is not PlayerId.PLAYER_TWO:
            return None

        coord = self.bot.choose_shot(self.engine.opponent_view(PlayerId.PLAYER_TWO))
        record = self.engine.fire(PlayerId.PLAYER_TWO, coord)
        if record.outcome in (ShotOutcome.ALREADY_SHOT, ShotOutcome.OUT_OF_BOUNDS):
            return None

        self.last_bot_shot = coord
        self._trigger_shot_feedback(record, PLAYER_GRID_RECT)

        if self.engine.phase is GamePhase.FINISHED:
            self.sound.play("defeat")
            self.bot_timer = 0.0
        elif self.engine.current_turn is PlayerId.PLAYER_TWO:
            self.bot_timer = self.next_bot_delay(chain=True)
        return record

    def _trigger_shot_feedback(self, record: ShotRecord, grid_rect: pygame.Rect) -> None:
        rect = self._cell_rect(grid_rect, record.coord)
        if record.outcome is ShotOutcome.MISS:
            self.effects.spawn_miss(rect.center)
            self.sound.play("miss")
        elif record.outcome is ShotOutcome.HIT:
            self.effects.spawn_hit(rect.center, rect)
            self.sound.play("hit")
        elif record.outcome is ShotOutcome.SUNK:
            if record.sunk_ship is not None:
                rects = [self._cell_rect(grid_rect, cell) for cell in record.sunk_ship.cells]
                centers = [r.center for r in rects]
                self.effects.spawn_sunk(centers, rects)
            else:
                self.effects.spawn_sunk([rect.center], [rect])
            self.sound.play("sunk")

    def _handle_setup_grid_click(self, coord: Coord) -> None:
        board = self.engine.board_for(PlayerId.PLAYER_ONE)
        existing = board.ship_at(coord)
        if existing is not None:
            board.remove_ship_at(coord)
            self.selected_length = existing.length
            self.placement_direction = (
                Direction.RIGHT if existing.orientation is Orientation.HORIZONTAL else Direction.DOWN
            )
            self.sound.play("click")
            return

        if self.selected_length is None:
            return
        remaining = self.remaining_to_place()
        if remaining.get(self.selected_length, 0) <= 0:
            self.select_next_unplaced_length()
            return
        origin, orientation = self.placement_direction.resolve_placement(coord, self.selected_length)
        if board.can_place_ship(self.selected_length, origin, orientation):
            board.place_ship(self.selected_length, origin, orientation)
            self.sound.play("place")
            self.select_next_unplaced_length()

    def _handle_menu_click(self, pos: tuple[int, int]) -> None:
        for difficulty, button in self._menu_diff_buttons.items():
            if button.contains(pos):
                self.set_difficulty(difficulty)
                return
        if self._menu_play_button.contains(pos):
            self.enter_setup()
            return
        if self._menu_quit_button.contains(pos):
            self.running = False

    def _handle_game_button_click(self, pos: tuple[int, int]) -> bool:
        if self._menu_button.contains(pos):
            self.return_to_menu()
            return True
        if self._mute_button.contains(pos):
            self.sound.toggle_mute()
            return True
        if self._full_button.contains(pos):
            self.toggle_fullscreen()
            return True

        if self.engine.phase is GamePhase.SETUP:
            remaining = self.remaining_to_place()
            for length, button in self._ship_buttons.items():
                if button.contains(pos) and remaining.get(length, 0) > 0:
                    self.selected_length = length
                    self.sound.play("click")
                    return True
            if self._rotate_button.contains(pos):
                self.rotate_placement()
                return True
            if self._random_button.contains(pos):
                self.place_random_player_fleet()
                return True
            if self._smart_button.contains(pos):
                self.place_smart_player_fleet()
                return True
            if self._clear_button.contains(pos):
                self.clear_player_fleet()
                return True
            if self._start_button.contains(pos) and not self._start_button.disabled:
                self.start_battle()
                return True
        elif self.engine.phase is GamePhase.FINISHED:
            if self._again_button.contains(pos):
                self.enter_setup()
                return True
            if self._finish_menu_button.contains(pos):
                self.return_to_menu()
                return True
        return False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return

        if event.type == pygame.VIDEORESIZE:
            if not self.fullscreen:
                w = max(640, event.w)
                h = max(400, event.h)
                self._windowed_size = (w, h)
                self.screen = pygame.display.set_mode(self._windowed_size, pygame.RESIZABLE)
            return

        if event.type == pygame.MOUSEMOTION:
            self.mouse_pos = self.window_to_canvas(event.pos)
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.fullscreen:
                    self.toggle_fullscreen()
                elif self.screen_mode is ScreenMode.GAME:
                    self.return_to_menu()
                else:
                    self.running = False
            elif event.key == pygame.K_F11:
                self.toggle_fullscreen()
            elif event.key == pygame.K_m:
                self.sound.toggle_mute()
            elif event.key == pygame.K_r and self.screen_mode is ScreenMode.GAME and self.engine.phase is GamePhase.SETUP:
                self.rotate_placement()
            return

        if event.type == pygame.MOUSEBUTTONDOWN:
            pos = self.window_to_canvas(event.pos)
            self.mouse_pos = pos
            if event.button == 3 and self.screen_mode is ScreenMode.GAME and self.engine.phase is GamePhase.SETUP:
                self.rotate_placement()
                return
            if event.button != 1:
                return
            if self.screen_mode is ScreenMode.MENU:
                self._handle_menu_click(pos)
                return
            if self._handle_game_button_click(pos):
                return
            if self.engine.phase is GamePhase.SETUP:
                coord = self.coord_from_pixel(PLAYER_GRID_RECT, pos)
                if coord is not None:
                    self._handle_setup_grid_click(coord)
            elif self.engine.phase is GamePhase.PLAYING:
                coord = self.coord_from_pixel(ENEMY_GRID_RECT, pos)
                if coord is not None:
                    self.fire_player_shot(coord)

    def _sync_menu_buttons(self) -> list[InkButton]:
        for difficulty, button in self._menu_diff_buttons.items():
            button.active = difficulty is self.difficulty
        return [*self._menu_diff_buttons.values(), self._menu_play_button, self._menu_quit_button]

    def _sync_game_buttons(self) -> tuple[list[InkButton], list[InkButton], InkButton, list[InkButton]]:
        self._mute_button.label = "Muted" if self.sound.muted else "Sound"
        self._mute_button.active = self.sound.muted
        self._full_button.label = "Window" if self.fullscreen else "Full"
        self._rotate_button.direction_icon = self.placement_direction

        remaining = self.remaining_to_place()
        for length, button in self._ship_buttons.items():
            count = remaining.get(length, 0)
            button.badge = f"x{count}"
            button.disabled = count == 0
            button.active = self.selected_length == length and count > 0

        self._start_button.disabled = not self.engine.board_for(PlayerId.PLAYER_ONE).is_fleet_complete

        utility_buttons = [self._menu_button, self._mute_button, self._full_button]
        setup_buttons = [
            *self._ship_buttons.values(),
            self._rotate_button,
            self._random_button,
            self._smart_button,
            self._clear_button,
        ]
        finish_buttons = [self._again_button, self._finish_menu_button]
        return utility_buttons, setup_buttons, self._start_button, finish_buttons

    def update(self, dt: float) -> None:
        self.effects.update(dt)
        if (
            self.screen_mode is ScreenMode.GAME
            and self.engine.phase is GamePhase.PLAYING
            and self.engine.current_turn is PlayerId.PLAYER_TWO
        ):
            self.bot_timer -= dt
            if self.bot_timer <= 0.0:
                self.execute_bot_shot()

    def render(self) -> None:
        if self.screen_mode is ScreenMode.MENU:
            self.renderer.draw_menu(self.canvas, self.mouse_pos, self._sync_menu_buttons())
            shake_x, shake_y = (0, 0)
        else:
            utility_buttons, setup_buttons, start_button, finish_buttons = self._sync_game_buttons()
            player_hover = self.coord_from_pixel(PLAYER_GRID_RECT, self.mouse_pos)
            enemy_hover = self.coord_from_pixel(ENEMY_GRID_RECT, self.mouse_pos)
            bot_thinking = (
                self.engine.phase is GamePhase.PLAYING
                and self.engine.current_turn is PlayerId.PLAYER_TWO
            )
            self.renderer.draw_game(
                surface=self.canvas,
                engine=self.engine,
                difficulty=self.difficulty,
                effects=self.effects,
                mouse_pos=self.mouse_pos,
                utility_buttons=utility_buttons,
                setup_buttons=setup_buttons,
                start_button=start_button,
                finish_buttons=finish_buttons,
                selected_length=self.selected_length,
                placement_direction=self.placement_direction,
                player_hover=player_hover,
                enemy_hover=enemy_hover,
                last_player_shot=self.last_player_shot,
                last_bot_shot=self.last_bot_shot,
                bot_thinking=bot_thinking,
            )
            shake_x, shake_y = self.effects.shake_offset()

        self.screen.fill(Palette.DESK_EDGE)
        _, offset_x, offset_y, scaled_w, scaled_h = self._viewport()
        if (scaled_w, scaled_h) == (BASE_WIDTH, BASE_HEIGHT):
            self.screen.blit(self.canvas, (offset_x + shake_x, offset_y + shake_y))
        else:
            scaled = pygame.transform.smoothscale(self.canvas, (scaled_w, scaled_h))
            self.screen.blit(scaled, (offset_x + shake_x, offset_y + shake_y))
        pygame.display.flip()

    def run(self) -> None:
        try:
            while self.running:
                dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
                for event in pygame.event.get():
                    self.handle_event(event)
                self.update(dt)
                self.render()
        finally:
            pygame.quit()


def run_app() -> None:
    app = SeaBattleApp()
    app.run()
