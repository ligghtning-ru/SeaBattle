from __future__ import annotations

from collections import Counter
import ctypes
from enum import Enum
import os
import random
import sys

import pygame

from seabattle.ai import BotDifficulty, BotStrategy, Heatmap, create_bot, place_fleet_tactically
from seabattle.core import (
    Board,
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

ARENA_SPEEDS: tuple[tuple[str, float], ...] = (
    ("1x", 0.42),
    ("3x", 0.14),
    ("10x", 0.045),
    ("Max", 0.01),
)


class ScreenMode(str, Enum):
    MENU = "menu"
    GAME = "game"
    ARENA = "arena"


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

        self.show_heatmap = False
        self._heatmap_cache: dict[PlayerId, Heatmap | None] = {
            PlayerId.PLAYER_ONE: None,
            PlayerId.PLAYER_TWO: None,
        }

        self.review_active = False
        self.review_step = 0
        self._review_heatmaps: list[Heatmap] = []
        self._review_cache_step = -1
        self._review_cached_boards: tuple[Board, Board, Coord | None, Coord | None] | None = None

        self.arena_diff_one = BotDifficulty.CLASSIC_V1
        self.arena_diff_two = BotDifficulty.HARD
        self.arena_bot_one: BotStrategy = create_bot(self.arena_diff_one)
        self.arena_bot_two: BotStrategy = create_bot(self.arena_diff_two)
        self.arena_speed_index = 1
        self.arena_paused = False
        self.arena_timer = 0.0
        self.arena_wins: list[int] = [0, 0]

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
            pygame.Rect(800, 562, 160, 58),
            "Play",
            highlight=Palette.STICKY_GREEN,
            seed=55,
        )
        self._menu_arena_button = InkButton(
            pygame.Rect(976, 562, 168, 58),
            "Bot vs Bot",
            highlight=Palette.STICKY_YELLOW,
            seed=57,
        )
        self._menu_quit_button = InkButton(
            pygame.Rect(1160, 562, 112, 58),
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
        self._review_enter_button = InkButton(
            pygame.Rect(800, 724, 152, 48),
            "Review",
            highlight=Palette.STICKY_YELLOW,
            seed=90,
        )
        self._again_button = InkButton(
            pygame.Rect(966, 724, 174, 48),
            "Play again",
            highlight=Palette.STICKY_GREEN,
            seed=91,
        )
        self._finish_menu_button = InkButton(
            pygame.Rect(1154, 724, 126, 48),
            "Menu",
            seed=92,
        )

        self._review_first_button = InkButton(pygame.Rect(800, 724, 52, 48), "|<", seed=191)
        self._review_prev_button = InkButton(pygame.Rect(860, 724, 56, 48), "<", seed=192)
        self._review_next_button = InkButton(pygame.Rect(924, 724, 56, 48), ">", seed=193)
        self._review_last_button = InkButton(pygame.Rect(988, 724, 52, 48), ">|", seed=194)
        self._review_again_button = InkButton(
            pygame.Rect(1054, 724, 130, 48),
            "Play again",
            highlight=Palette.STICKY_GREEN,
            seed=195,
        )
        self._review_menu_button = InkButton(pygame.Rect(1192, 724, 88, 48), "Menu", seed=196)

        self._heatmap_button = InkButton(
            pygame.Rect(472, 738, 168, 40),
            "Bot heatmap [H]",
            highlight=Palette.STICKY_YELLOW,
            seed=95,
        )

        self._arena_bot1_buttons: dict[BotDifficulty, InkButton] = {
            BotDifficulty.EASY: InkButton(pygame.Rect(160, 682, 102, 40), "Easy", seed=121),
            BotDifficulty.CLASSIC_V1: InkButton(pygame.Rect(270, 682, 128, 40), "Classic v1", seed=122),
            BotDifficulty.MEDIUM: InkButton(pygame.Rect(406, 682, 114, 40), "Medium", seed=123),
            BotDifficulty.HARD: InkButton(pygame.Rect(528, 682, 112, 40), "Hard", seed=124),
        }
        self._arena_bot2_buttons: dict[BotDifficulty, InkButton] = {
            BotDifficulty.EASY: InkButton(pygame.Rect(800, 682, 102, 40), "Easy", seed=131),
            BotDifficulty.CLASSIC_V1: InkButton(pygame.Rect(910, 682, 128, 40), "Classic v1", seed=132),
            BotDifficulty.MEDIUM: InkButton(pygame.Rect(1046, 682, 114, 40), "Medium", seed=133),
            BotDifficulty.HARD: InkButton(pygame.Rect(1168, 682, 112, 40), "Hard", seed=134),
        }
        self._arena_shuffle_button = InkButton(pygame.Rect(160, 736, 168, 42), "Shuffle fleets", seed=141)
        self._arena_setup_heat_button = InkButton(
            pygame.Rect(340, 736, 156, 42),
            "Heatmap [H]",
            highlight=Palette.STICKY_YELLOW,
            seed=142,
        )
        self._arena_start_button = InkButton(
            pygame.Rect(800, 736, 172, 44),
            "Start duel",
            highlight=Palette.STICKY_GREEN,
            seed=143,
        )
        self._arena_setup_speed_buttons: list[InkButton] = [
            InkButton(pygame.Rect(998, 738, 62, 40), "1x", seed=151),
            InkButton(pygame.Rect(1066, 738, 62, 40), "3x", seed=152),
            InkButton(pygame.Rect(1134, 738, 68, 40), "10x", seed=153),
            InkButton(pygame.Rect(1208, 738, 72, 40), "Max", seed=154),
        ]

        self._arena_pause_button = InkButton(pygame.Rect(800, 738, 88, 40), "Pause", seed=161)
        self._arena_step_button = InkButton(pygame.Rect(894, 738, 62, 40), "Step", seed=162)
        self._arena_play_speed_buttons: list[InkButton] = [
            InkButton(pygame.Rect(968, 738, 44, 40), "1x", seed=171),
            InkButton(pygame.Rect(1018, 738, 44, 40), "3x", seed=172),
            InkButton(pygame.Rect(1068, 738, 50, 40), "10x", seed=173),
            InkButton(pygame.Rect(1124, 738, 54, 40), "Max", seed=174),
        ]
        self._arena_setup_button = InkButton(pygame.Rect(1190, 738, 90, 40), "Setup", seed=175)

        self._arena_rematch_button = InkButton(
            pygame.Rect(800, 736, 152, 44),
            "Rematch",
            highlight=Palette.STICKY_GREEN,
            seed=181,
        )
        self._arena_change_button = InkButton(pygame.Rect(966, 736, 160, 44), "Change bots", seed=182)
        self._arena_finish_menu_button = InkButton(pygame.Rect(1140, 736, 140, 44), "Menu", seed=183)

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
        return (int((pos[0] - offset_x) / scale), int((pos[1] - offset_y) / scale))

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

    def _clear_review(self) -> None:
        self.review_active = False
        self.review_step = 0
        self._review_heatmaps = []
        self._review_cache_step = -1
        self._review_cached_boards = None

    def _record_review_heatmap(self) -> None:
        self._review_heatmaps.append(
            self.bot.compute_heatmap(self.engine.opponent_view(PlayerId.PLAYER_TWO))
        )

    def enter_review(self) -> bool:
        if self.screen_mode is not ScreenMode.GAME or self.engine.phase is not GamePhase.FINISHED:
            return False
        self.review_active = True
        self.show_heatmap = True
        self.review_step = 0
        self._review_cache_step = -1
        self._review_cached_boards = None
        self.effects.clear()
        self.sound.play("click")
        return True

    def set_review_step(self, step: int) -> int:
        total = len(self.engine.history)
        clamped = max(0, min(total, step))
        if clamped != self.review_step:
            self.review_step = clamped
            self._review_cache_step = -1
            self.effects.clear()
            self.sound.play("click")
        return self.review_step

    def step_review(self, delta: int) -> int:
        return self.set_review_step(self.review_step + delta)

    def _get_review_snapshot(self) -> tuple[Board, Board, Coord | None, Coord | None]:
        if self._review_cache_step == self.review_step and self._review_cached_boards is not None:
            return self._review_cached_boards

        p1 = Board(self.engine.size, self.engine.fleet_spec, auto_reveal_perimeter=False)
        p2 = Board(self.engine.size, self.engine.fleet_spec, auto_reveal_perimeter=False)
        for ship in self.engine.board_for(PlayerId.PLAYER_ONE).ships:
            p1.place_ship(ship.length, ship.origin, ship.orientation)
        for ship in self.engine.board_for(PlayerId.PLAYER_TWO).ships:
            p2.place_ship(ship.length, ship.origin, ship.orientation)

        last_p: Coord | None = None
        last_b: Coord | None = None
        for record in self.engine.history[: self.review_step]:
            if record.shooter is PlayerId.PLAYER_ONE:
                p2.receive_shot(record.coord)
                last_p = record.coord
            else:
                p1.receive_shot(record.coord)
                last_b = record.coord

        self._review_cache_step = self.review_step
        self._review_cached_boards = (p1, p2, last_p, last_b)
        return self._review_cached_boards

    def _review_caption(self) -> str:
        if self.review_step == 0:
            return "Start of match"
        rec = self.engine.history[self.review_step - 1]
        who = "You" if rec.shooter is PlayerId.PLAYER_ONE else "Bot"
        if rec.outcome is ShotOutcome.SUNK:
            outcome = f"sunk {rec.sunk_ship.length}-deck" if rec.sunk_ship is not None else "sunk"
        elif rec.outcome is ShotOutcome.HIT:
            outcome = "hit"
        else:
            outcome = "miss"
        return f"#{rec.turn}  {who} shot {rec.coord.to_label()} — {outcome}"

    def toggle_heatmap(self) -> bool:
        allowed = self.screen_mode is ScreenMode.ARENA or (
            self.screen_mode is ScreenMode.GAME and self.review_active
        )
        if not allowed:
            return False
        self.show_heatmap = not self.show_heatmap
        self.refresh_heatmaps()
        self.sound.play("click")
        return self.show_heatmap

    def refresh_heatmaps(self) -> None:
        if not self.show_heatmap or self.screen_mode is not ScreenMode.ARENA:
            self._heatmap_cache[PlayerId.PLAYER_ONE] = None
            self._heatmap_cache[PlayerId.PLAYER_TWO] = None
            return

        self._heatmap_cache[PlayerId.PLAYER_ONE] = self.arena_bot_one.compute_heatmap(
            self.engine.opponent_view(PlayerId.PLAYER_ONE)
        )
        self._heatmap_cache[PlayerId.PLAYER_TWO] = self.arena_bot_two.compute_heatmap(
            self.engine.opponent_view(PlayerId.PLAYER_TWO)
        )

    def current_bot_heatmap(self) -> Heatmap | None:
        if not self.show_heatmap:
            return None
        if self.screen_mode is ScreenMode.GAME:
            if self.review_active and 0 <= self.review_step < len(self._review_heatmaps):
                return self._review_heatmaps[self.review_step]
            return None
        if self.screen_mode is ScreenMode.ARENA:
            if self._heatmap_cache[PlayerId.PLAYER_TWO] is None:
                self.refresh_heatmaps()
            return self._heatmap_cache[PlayerId.PLAYER_TWO]
        return None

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
        self.show_heatmap = False
        self._clear_review()
        self.selected_length = 4
        self.placement_direction = Direction.RIGHT
        self.bot_timer = 0.0
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.refresh_heatmaps()
        self.sound.play("click")

    def enter_arena(self, *, reset_score: bool = True) -> None:
        self.screen_mode = ScreenMode.ARENA
        self._clear_review()
        if reset_score:
            self.arena_wins = [0, 0]
        self.arena_paused = False
        self.arena_timer = 0.0
        self.shuffle_arena_fleets()
        self.sound.play("click")

    def set_arena_bot(self, slot: int, difficulty: BotDifficulty) -> bool:
        if self.screen_mode is not ScreenMode.ARENA or self.engine.phase is not GamePhase.SETUP:
            return False
        changed = False
        if slot == 1 and difficulty is not self.arena_diff_one:
            self.arena_diff_one = difficulty
            changed = True
        elif slot == 2 and difficulty is not self.arena_diff_two:
            self.arena_diff_two = difficulty
            changed = True
        if changed:
            self.arena_wins = [0, 0]
            self.shuffle_arena_fleets()
            self.sound.play("click")
        return True

    def shuffle_arena_fleets(self) -> None:
        self.engine.reset()
        self.arena_bot_one = create_bot(self.arena_diff_one)
        self.arena_bot_two = create_bot(self.arena_diff_two)
        self.arena_bot_one.place_fleet(self.engine.board_for(PlayerId.PLAYER_ONE))
        self.arena_bot_two.place_fleet(self.engine.board_for(PlayerId.PLAYER_TWO))
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.refresh_heatmaps()

    def start_arena_duel(self) -> bool:
        if self.screen_mode is not ScreenMode.ARENA or self.engine.phase is not GamePhase.SETUP:
            return False
        p1 = self.engine.board_for(PlayerId.PLAYER_ONE)
        p2 = self.engine.board_for(PlayerId.PLAYER_TWO)
        if not (p1.is_fleet_complete and p2.is_fleet_complete):
            self.shuffle_arena_fleets()
        self.arena_bot_one.reset()
        self.arena_bot_two.reset()
        starter = PlayerId.PLAYER_ONE if (sum(self.arena_wins) % 2 == 0) else PlayerId.PLAYER_TWO
        self.engine.start_game(starting_player=starter)
        self.arena_paused = False
        self.arena_timer = 0.05
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.refresh_heatmaps()
        self.sound.play("place")
        return True

    def rematch_arena(self) -> None:
        self.shuffle_arena_fleets()
        self.start_arena_duel()

    def toggle_arena_pause(self) -> bool:
        if self.screen_mode is ScreenMode.ARENA and self.engine.phase is GamePhase.PLAYING:
            self.arena_paused = not self.arena_paused
            self.sound.play("click")
        return self.arena_paused

    def set_arena_speed(self, index: int) -> None:
        self.arena_speed_index = max(0, min(len(ARENA_SPEEDS) - 1, index))
        self.sound.play("click")

    def step_arena_shot(self) -> ShotRecord | None:
        if self.screen_mode is not ScreenMode.ARENA or self.engine.phase is not GamePhase.PLAYING:
            return None

        active = self.engine.current_turn
        bot = self.arena_bot_one if active is PlayerId.PLAYER_ONE else self.arena_bot_two
        target_grid = ENEMY_GRID_RECT if active is PlayerId.PLAYER_ONE else PLAYER_GRID_RECT

        coord = bot.choose_shot(self.engine.opponent_view(active))
        record = self.engine.fire(active, coord)
        if record.outcome in (ShotOutcome.ALREADY_SHOT, ShotOutcome.OUT_OF_BOUNDS):
            return None

        if active is PlayerId.PLAYER_ONE:
            self.last_player_shot = coord
        else:
            self.last_bot_shot = coord

        play_miss = self.arena_speed_index < 2
        self._trigger_shot_feedback(record, target_grid, play_miss_sound=play_miss)
        self.refresh_heatmaps()

        if self.engine.phase is GamePhase.FINISHED:
            if self.engine.winner is PlayerId.PLAYER_ONE:
                self.arena_wins[0] += 1
            elif self.engine.winner is PlayerId.PLAYER_TWO:
                self.arena_wins[1] += 1
            self.sound.play("victory")
        return record

    def return_to_menu(self) -> None:
        self.engine.reset()
        self.bot.reset()
        self.screen_mode = ScreenMode.MENU
        self.show_heatmap = False
        self._clear_review()
        self.bot_timer = 0.0
        self.arena_timer = 0.0
        self.arena_paused = False
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.refresh_heatmaps()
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
        self.show_heatmap = False
        self._clear_review()
        self._record_review_heatmap()
        self.bot_timer = 0.0
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.refresh_heatmaps()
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
        self._record_review_heatmap()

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
        self._record_review_heatmap()

        if self.engine.phase is GamePhase.FINISHED:
            self.sound.play("defeat")
            self.bot_timer = 0.0
        elif self.engine.current_turn is PlayerId.PLAYER_TWO:
            self.bot_timer = self.next_bot_delay(chain=True)
        return record

    def _trigger_shot_feedback(
        self,
        record: ShotRecord,
        grid_rect: pygame.Rect,
        *,
        play_miss_sound: bool = True,
    ) -> None:
        rect = self._cell_rect(grid_rect, record.coord)
        if record.outcome is ShotOutcome.MISS:
            self.effects.spawn_miss(rect.center)
            if play_miss_sound:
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
        if self._menu_arena_button.contains(pos):
            self.enter_arena()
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
            return False

        if self.engine.phase is GamePhase.FINISHED:
            if self.review_active:
                if self._heatmap_button.contains(pos):
                    self.toggle_heatmap()
                    return True
                if self._review_first_button.contains(pos):
                    self.set_review_step(0)
                    return True
                if self._review_prev_button.contains(pos):
                    self.step_review(-1)
                    return True
                if self._review_next_button.contains(pos):
                    self.step_review(1)
                    return True
                if self._review_last_button.contains(pos):
                    self.set_review_step(len(self.engine.history))
                    return True
                if self._review_again_button.contains(pos):
                    self.enter_setup()
                    return True
                if self._review_menu_button.contains(pos):
                    self.return_to_menu()
                    return True
                return False

            if self._review_enter_button.contains(pos):
                self.enter_review()
                return True
            if self._again_button.contains(pos):
                self.enter_setup()
                return True
            if self._finish_menu_button.contains(pos):
                self.return_to_menu()
                return True
        return False

    def _handle_arena_button_click(self, pos: tuple[int, int]) -> bool:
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
            for difficulty, button in self._arena_bot1_buttons.items():
                if button.contains(pos):
                    self.set_arena_bot(1, difficulty)
                    return True
            for difficulty, button in self._arena_bot2_buttons.items():
                if button.contains(pos):
                    self.set_arena_bot(2, difficulty)
                    return True
            if self._arena_shuffle_button.contains(pos):
                self.shuffle_arena_fleets()
                self.sound.play("place")
                return True
            if self._arena_setup_heat_button.contains(pos):
                self.toggle_heatmap()
                return True
            if self._arena_start_button.contains(pos):
                self.start_arena_duel()
                return True
            for idx, button in enumerate(self._arena_setup_speed_buttons):
                if button.contains(pos):
                    self.set_arena_speed(idx)
                    return True
            return False

        if self._heatmap_button.contains(pos):
            self.toggle_heatmap()
            return True

        if self.engine.phase is GamePhase.PLAYING:
            if self._arena_pause_button.contains(pos):
                self.toggle_arena_pause()
                return True
            if self._arena_step_button.contains(pos):
                self.arena_paused = True
                self.step_arena_shot()
                return True
            for idx, button in enumerate(self._arena_play_speed_buttons):
                if button.contains(pos):
                    self.set_arena_speed(idx)
                    return True
            if self._arena_setup_button.contains(pos):
                self.enter_arena(reset_score=False)
                return True
            return False

        if self._arena_rematch_button.contains(pos):
            self.rematch_arena()
            return True
        if self._arena_change_button.contains(pos):
            self.enter_arena(reset_score=False)
            return True
        if self._arena_finish_menu_button.contains(pos):
            self.return_to_menu()
            return True
        return False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return

        if event.type == pygame.VIDEORESIZE:
            if not self.fullscreen:
                self._windowed_size = (max(640, event.w), max(400, event.h))
                self.screen = pygame.display.set_mode(self._windowed_size, pygame.RESIZABLE)
            return

        if event.type == pygame.MOUSEMOTION:
            self.mouse_pos = self.window_to_canvas(event.pos)
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.fullscreen:
                    self.toggle_fullscreen()
                elif self.screen_mode in (ScreenMode.GAME, ScreenMode.ARENA):
                    self.return_to_menu()
                else:
                    self.running = False
            elif event.key == pygame.K_F11:
                self.toggle_fullscreen()
            elif event.key == pygame.K_m:
                self.sound.toggle_mute()
            elif event.key == pygame.K_r and self.screen_mode is ScreenMode.GAME and self.engine.phase is GamePhase.SETUP:
                self.rotate_placement()
            elif event.key == pygame.K_h:
                if self.screen_mode is ScreenMode.ARENA or (
                    self.screen_mode is ScreenMode.GAME and self.review_active
                ):
                    self.toggle_heatmap()
            elif self.screen_mode is ScreenMode.GAME and self.review_active and event.key in (pygame.K_LEFT, pygame.K_a):
                self.step_review(-1)
            elif self.screen_mode is ScreenMode.GAME and self.review_active and event.key in (pygame.K_RIGHT, pygame.K_d):
                self.step_review(1)
            elif self.screen_mode is ScreenMode.GAME and self.review_active and event.key == pygame.K_HOME:
                self.set_review_step(0)
            elif self.screen_mode is ScreenMode.GAME and self.review_active and event.key == pygame.K_END:
                self.set_review_step(len(self.engine.history))
            elif event.key == pygame.K_SPACE and self.screen_mode is ScreenMode.ARENA and self.engine.phase is GamePhase.PLAYING:
                self.toggle_arena_pause()
            elif event.key in (pygame.K_PLUS, pygame.K_EQUALS) and self.screen_mode is ScreenMode.ARENA:
                self.set_arena_speed(self.arena_speed_index + 1)
            elif event.key == pygame.K_MINUS and self.screen_mode is ScreenMode.ARENA:
                self.set_arena_speed(self.arena_speed_index - 1)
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
            if self.screen_mode is ScreenMode.ARENA:
                self._handle_arena_button_click(pos)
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
        return [
            *self._menu_diff_buttons.values(),
            self._menu_play_button,
            self._menu_arena_button,
            self._menu_quit_button,
        ]

    def _sync_utility_buttons(self) -> list[InkButton]:
        self._mute_button.label = "Muted" if self.sound.muted else "Sound"
        self._mute_button.active = self.sound.muted
        self._full_button.label = "Window" if self.fullscreen else "Full"
        return [self._menu_button, self._mute_button, self._full_button]

    def _sync_game_buttons(
        self,
    ) -> tuple[list[InkButton], list[InkButton], InkButton, list[InkButton], list[InkButton], InkButton]:
        utility_buttons = self._sync_utility_buttons()
        self._rotate_button.direction_icon = self.placement_direction

        remaining = self.remaining_to_place()
        for length, button in self._ship_buttons.items():
            count = remaining.get(length, 0)
            button.badge = f"x{count}"
            button.disabled = count == 0
            button.active = self.selected_length == length and count > 0

        self._start_button.disabled = not self.engine.board_for(PlayerId.PLAYER_ONE).is_fleet_complete
        self._heatmap_button.active = self.show_heatmap
        self._heatmap_button.label = "Heatmap: ON" if self.show_heatmap else "Heatmap [H]"

        total = len(self.engine.history)
        self._review_first_button.disabled = self.review_step <= 0
        self._review_prev_button.disabled = self.review_step <= 0
        self._review_next_button.disabled = self.review_step >= total
        self._review_last_button.disabled = self.review_step >= total

        setup_buttons = [
            *self._ship_buttons.values(),
            self._rotate_button,
            self._random_button,
            self._smart_button,
            self._clear_button,
        ]
        finish_buttons = [self._review_enter_button, self._again_button, self._finish_menu_button]
        review_buttons = [
            self._review_first_button,
            self._review_prev_button,
            self._review_next_button,
            self._review_last_button,
            self._review_again_button,
            self._review_menu_button,
        ]
        return utility_buttons, setup_buttons, self._start_button, finish_buttons, review_buttons, self._heatmap_button

    def _sync_arena_buttons(
        self,
    ) -> tuple[list[InkButton], list[InkButton], list[InkButton], list[InkButton], list[InkButton], list[InkButton]]:
        utility_buttons = self._sync_utility_buttons()
        for difficulty, button in self._arena_bot1_buttons.items():
            button.active = difficulty is self.arena_diff_one
        for difficulty, button in self._arena_bot2_buttons.items():
            button.active = difficulty is self.arena_diff_two

        self._arena_setup_heat_button.active = self.show_heatmap
        self._arena_setup_heat_button.label = "Heatmap: ON" if self.show_heatmap else "Heatmap [H]"
        self._heatmap_button.active = self.show_heatmap
        self._heatmap_button.label = "Heatmap: ON" if self.show_heatmap else "Bot heatmap [H]"
        self._arena_pause_button.label = "Resume" if self.arena_paused else "Pause"
        self._arena_pause_button.active = self.arena_paused

        for idx, button in enumerate(self._arena_setup_speed_buttons):
            button.active = idx == self.arena_speed_index
        for idx, button in enumerate(self._arena_play_speed_buttons):
            button.active = idx == self.arena_speed_index

        setup_left = [
            *self._arena_bot1_buttons.values(),
            self._arena_shuffle_button,
            self._arena_setup_heat_button,
        ]
        setup_right = [
            *self._arena_bot2_buttons.values(),
            self._arena_start_button,
            *self._arena_setup_speed_buttons,
        ]
        play_left = [self._heatmap_button]
        play_right = [
            self._arena_pause_button,
            self._arena_step_button,
            *self._arena_play_speed_buttons,
            self._arena_setup_button,
        ]
        finish_right = [
            self._arena_rematch_button,
            self._arena_change_button,
            self._arena_finish_menu_button,
        ]
        return utility_buttons, setup_left, setup_right, play_left, play_right, finish_right

    def update(self, dt: float) -> None:
        self.effects.update(dt)
        if self.screen_mode is ScreenMode.GAME:
            if self.engine.phase is GamePhase.PLAYING and self.engine.current_turn is PlayerId.PLAYER_TWO:
                self.bot_timer -= dt
                if self.bot_timer <= 0.0:
                    self.execute_bot_shot()
        elif self.screen_mode is ScreenMode.ARENA:
            if self.engine.phase is GamePhase.PLAYING and not self.arena_paused:
                self.arena_timer -= dt
                delay = ARENA_SPEEDS[self.arena_speed_index][1]
                shots_this_frame = 0
                while self.arena_timer <= 0.0 and self.engine.phase is GamePhase.PLAYING and shots_this_frame < 4:
                    self.step_arena_shot()
                    self.arena_timer += delay
                    shots_this_frame += 1

    def render(self) -> None:
        if self.screen_mode is ScreenMode.MENU:
            self.renderer.draw_menu(self.canvas, self.mouse_pos, self._sync_menu_buttons())
            shake_x, shake_y = (0, 0)
        elif self.screen_mode is ScreenMode.ARENA:
            utility, setup_left, setup_right, play_left, play_right, finish_right = self._sync_arena_buttons()
            self.renderer.draw_arena(
                surface=self.canvas,
                engine=self.engine,
                diff_one=self.arena_diff_one,
                diff_two=self.arena_diff_two,
                arena_wins=self.arena_wins,
                arena_paused=self.arena_paused,
                effects=self.effects,
                mouse_pos=self.mouse_pos,
                utility_buttons=utility,
                setup_left_buttons=setup_left,
                setup_right_buttons=setup_right,
                play_left_buttons=play_left,
                play_right_buttons=play_right,
                finish_right_buttons=finish_right,
                bot_one_heatmap=self._heatmap_cache[PlayerId.PLAYER_ONE] if self.show_heatmap else None,
                bot_two_heatmap=self._heatmap_cache[PlayerId.PLAYER_TWO] if self.show_heatmap else None,
                last_bot_one_shot=self.last_player_shot,
                last_bot_two_shot=self.last_bot_shot,
            )
            shake_x, shake_y = self.effects.shake_offset()
        else:
            utility, setup_buttons, start_button, finish_buttons, review_buttons, heatmap_button = self._sync_game_buttons()
            player_hover = self.coord_from_pixel(PLAYER_GRID_RECT, self.mouse_pos)
            enemy_hover = self.coord_from_pixel(ENEMY_GRID_RECT, self.mouse_pos)
            bot_thinking = (
                self.engine.phase is GamePhase.PLAYING
                and self.engine.current_turn is PlayerId.PLAYER_TWO
            )
            review_boards: tuple[Board, Board] | None = None
            last_p = self.last_player_shot
            last_b = self.last_bot_shot
            review_caption = ""
            if self.review_active:
                snap_p1, snap_p2, last_p, last_b = self._get_review_snapshot()
                review_boards = (snap_p1, snap_p2)
                review_caption = self._review_caption()
            self.renderer.draw_game(
                surface=self.canvas,
                engine=self.engine,
                difficulty=self.difficulty,
                effects=self.effects,
                mouse_pos=self.mouse_pos,
                utility_buttons=utility,
                setup_buttons=setup_buttons,
                start_button=start_button,
                finish_buttons=finish_buttons,
                heatmap_button=heatmap_button,
                heatmap=self.current_bot_heatmap(),
                selected_length=self.selected_length,
                placement_direction=self.placement_direction,
                player_hover=player_hover,
                enemy_hover=enemy_hover,
                last_player_shot=last_p,
                last_bot_shot=last_b,
                bot_thinking=bot_thinking,
                review_active=self.review_active,
                review_step=self.review_step,
                review_total=len(self.engine.history),
                review_boards=review_boards,
                review_caption=review_caption,
                review_buttons=review_buttons,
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
