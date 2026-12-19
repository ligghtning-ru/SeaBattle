from __future__ import annotations

from collections import Counter
import ctypes
import os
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
from .renderer import DIFFICULTY_LABELS, GameRenderer
from .sound import SoundManager
from .theme import (
    CELL_SIZE,
    ENEMY_GRID_RECT,
    FPS,
    PLAYER_GRID_RECT,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    Palette,
    load_fonts,
)
from .widgets import Button


class SeaBattleApp:
    def __init__(self) -> None:
        if sys.platform == "win32" and os.environ.get("SDL_VIDEODRIVER") != "dummy":
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass

        pygame.init()
        pygame.font.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("SeaBattle v2.0 — Tactical Command")
        self.clock = pygame.time.Clock()
        self.fonts = load_fonts()
        self.renderer = GameRenderer(self.fonts)
        self.sound = SoundManager()
        self.effects = EffectManager()

        self.engine = GameEngine()
        self.difficulty = BotDifficulty.HARD
        self.bot: BotStrategy = create_bot(self.difficulty)
        self.selected_length: int | None = 4
        self.placement_orientation = Orientation.HORIZONTAL
        self.bot_turn_delay = 0.42
        self.bot_timer = 0.0
        self.last_player_shot: Coord | None = None
        self.last_bot_shot: Coord | None = None
        self.running = True
        self.mouse_pos: tuple[int, int] = (0, 0)

        self._difficulty_buttons: dict[BotDifficulty, Button] = {
            BotDifficulty.EASY: Button(pygame.Rect(682, 12, 72, 34), DIFFICULTY_LABELS[BotDifficulty.EASY]),
            BotDifficulty.CLASSIC_V1: Button(pygame.Rect(762, 12, 96, 34), DIFFICULTY_LABELS[BotDifficulty.CLASSIC_V1]),
            BotDifficulty.MEDIUM: Button(pygame.Rect(866, 12, 82, 34), DIFFICULTY_LABELS[BotDifficulty.MEDIUM]),
            BotDifficulty.HARD: Button(pygame.Rect(956, 12, 68, 34), DIFFICULTY_LABELS[BotDifficulty.HARD]),
        }
        self._sound_button = Button(pygame.Rect(1042, 12, 92, 34), "Sound: ON")
        self._new_game_button = Button(pygame.Rect(1142, 12, 114, 34), "New Game")

        self._ship_buttons: dict[int, Button] = {
            4: Button(pygame.Rect(44, 594, 110, 46), "4-Deck"),
            3: Button(pygame.Rect(162, 594, 110, 46), "3-Deck"),
            2: Button(pygame.Rect(280, 594, 110, 46), "2-Deck"),
            1: Button(pygame.Rect(398, 594, 110, 46), "1-Deck"),
        }
        self._rotate_button = Button(pygame.Rect(536, 594, 124, 46), "Rotate [R]")
        self._random_button = Button(pygame.Rect(670, 594, 104, 46), "Random")
        self._tactical_button = Button(pygame.Rect(784, 594, 104, 46), "Tactical")
        self._clear_button = Button(pygame.Rect(898, 594, 92, 46), "Clear")
        self._launch_button = Button(
            pygame.Rect(1024, 592, 210, 50),
            "LAUNCH BATTLE",
            accent=Palette.ACCENT_GREEN,
        )
        self._play_again_button = Button(
            pygame.Rect(1036, 586, 198, 48),
            "PLAY AGAIN",
            accent=Palette.ACCENT_GREEN,
        )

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

    def place_random_player_fleet(self) -> None:
        if self.engine.phase is not GamePhase.SETUP:
            return
        place_fleet_randomly(self.engine.board_for(PlayerId.PLAYER_ONE))
        self.selected_length = None
        self.sound.play("place")

    def place_tactical_player_fleet(self) -> None:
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

    def set_difficulty(self, difficulty: BotDifficulty) -> None:
        if difficulty is self.difficulty:
            return
        self.difficulty = difficulty
        self.bot = create_bot(difficulty)
        self.sound.play("click")

    def start_battle(self) -> bool:
        if self.engine.phase is not GamePhase.SETUP:
            return False
        player_board = self.engine.board_for(PlayerId.PLAYER_ONE)
        if not player_board.is_fleet_complete:
            return False
        enemy_board = self.engine.board_for(PlayerId.PLAYER_TWO)
        enemy_board.clear()
        self.bot.reset()
        self.bot.place_fleet(enemy_board)
        self.engine.start_game(starting_player=PlayerId.PLAYER_ONE)
        self.bot_timer = 0.0
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.sound.play("place")
        return True

    def fire_player_shot(self, coord: Coord) -> ShotRecord | None:
        if self.engine.phase is not GamePhase.PLAYING:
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
            self.bot_timer = self.bot_turn_delay
        return record

    def execute_bot_shot(self) -> ShotRecord | None:
        if self.engine.phase is not GamePhase.PLAYING:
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
            self.bot_timer = self.bot_turn_delay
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

    def new_game(self) -> None:
        self.engine.reset()
        self.bot.reset()
        self.selected_length = 4
        self.placement_orientation = Orientation.HORIZONTAL
        self.bot_timer = 0.0
        self.last_player_shot = None
        self.last_bot_shot = None
        self.effects.clear()
        self.sound.play("click")

    def _handle_setup_grid_click(self, coord: Coord) -> None:
        board = self.engine.board_for(PlayerId.PLAYER_ONE)
        existing = board.ship_at(coord)
        if existing is not None:
            board.remove_ship_at(coord)
            self.selected_length = existing.length
            self.placement_orientation = existing.orientation
            self.sound.play("click")
            return

        if self.selected_length is None:
            return
        remaining = self.remaining_to_place()
        if remaining.get(self.selected_length, 0) <= 0:
            self.select_next_unplaced_length()
            return
        if board.can_place_ship(self.selected_length, coord, self.placement_orientation):
            board.place_ship(self.selected_length, coord, self.placement_orientation)
            self.sound.play("place")
            self.select_next_unplaced_length()

    def _handle_button_click(self, pos: tuple[int, int]) -> bool:
        for difficulty, button in self._difficulty_buttons.items():
            if button.contains(pos):
                self.set_difficulty(difficulty)
                return True
        if self._sound_button.contains(pos):
            self.sound.toggle_mute()
            return True
        if self._new_game_button.contains(pos):
            self.new_game()
            return True

        if self.engine.phase is GamePhase.SETUP:
            remaining = self.remaining_to_place()
            for length, button in self._ship_buttons.items():
                if button.contains(pos) and remaining.get(length, 0) > 0:
                    self.selected_length = length
                    self.sound.play("click")
                    return True
            if self._rotate_button.contains(pos):
                self.placement_orientation = self.placement_orientation.toggled()
                self.sound.play("click")
                return True
            if self._random_button.contains(pos):
                self.place_random_player_fleet()
                return True
            if self._tactical_button.contains(pos):
                self.place_tactical_player_fleet()
                return True
            if self._clear_button.contains(pos):
                self.clear_player_fleet()
                return True
            if self._launch_button.contains(pos) and not self._launch_button.disabled:
                self.start_battle()
                return True
        elif self.engine.phase is GamePhase.FINISHED:
            if self._play_again_button.contains(pos):
                self.new_game()
                return True
        return False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return

        if event.type == pygame.MOUSEMOTION:
            self.mouse_pos = event.pos
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.running = False
            elif event.key == pygame.K_r and self.engine.phase is GamePhase.SETUP:
                self.placement_orientation = self.placement_orientation.toggled()
                self.sound.play("click")
            elif event.key == pygame.K_n:
                self.new_game()
            elif event.key == pygame.K_m:
                self.sound.toggle_mute()
            return

        if event.type == pygame.MOUSEBUTTONDOWN:
            self.mouse_pos = event.pos
            if event.button == 3 and self.engine.phase is GamePhase.SETUP:
                self.placement_orientation = self.placement_orientation.toggled()
                self.sound.play("click")
                return
            if event.button != 1:
                return
            if self._handle_button_click(event.pos):
                return
            if self.engine.phase is GamePhase.SETUP:
                coord = self.coord_from_pixel(PLAYER_GRID_RECT, event.pos)
                if coord is not None:
                    self._handle_setup_grid_click(coord)
            elif self.engine.phase is GamePhase.PLAYING:
                coord = self.coord_from_pixel(ENEMY_GRID_RECT, event.pos)
                if coord is not None:
                    self.fire_player_shot(coord)

    def _sync_button_states(self) -> tuple[list[Button], list[Button], list[Button]]:
        for difficulty, button in self._difficulty_buttons.items():
            button.active = difficulty is self.difficulty
        self._sound_button.label = "Sound: OFF" if self.sound.muted else "Sound: ON"
        self._sound_button.active = self.sound.muted

        remaining = self.remaining_to_place()
        for length, button in self._ship_buttons.items():
            count = remaining.get(length, 0)
            button.badge = f"x{count}"
            button.disabled = count == 0
            button.active = self.selected_length == length and count > 0

        self._launch_button.disabled = not self.engine.board_for(PlayerId.PLAYER_ONE).is_fleet_complete

        header_buttons = [
            *self._difficulty_buttons.values(),
            self._sound_button,
            self._new_game_button,
        ]
        setup_buttons = [
            *self._ship_buttons.values(),
            self._rotate_button,
            self._random_button,
            self._tactical_button,
            self._clear_button,
            self._launch_button,
        ]
        finish_buttons = [self._play_again_button]
        return header_buttons, setup_buttons, finish_buttons

    def update(self, dt: float) -> None:
        self.effects.update(dt)
        if self.engine.phase is GamePhase.PLAYING and self.engine.current_turn is PlayerId.PLAYER_TWO:
            self.bot_timer -= dt
            if self.bot_timer <= 0.0:
                self.execute_bot_shot()

    def render(self) -> None:
        header_buttons, setup_buttons, finish_buttons = self._sync_button_states()
        player_hover = self.coord_from_pixel(PLAYER_GRID_RECT, self.mouse_pos)
        enemy_hover = self.coord_from_pixel(ENEMY_GRID_RECT, self.mouse_pos)
        bot_thinking = self.engine.phase is GamePhase.PLAYING and self.engine.current_turn is PlayerId.PLAYER_TWO

        shake_x, shake_y = self.effects.shake_offset()
        target = self.screen if (shake_x == 0 and shake_y == 0) else pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.renderer.draw_frame(
            surface=target,
            engine=self.engine,
            difficulty=self.difficulty,
            effects=self.effects,
            mouse_pos=self.mouse_pos,
            header_buttons=header_buttons,
            setup_buttons=setup_buttons,
            finish_buttons=finish_buttons,
            selected_length=self.selected_length,
            placement_orientation=self.placement_orientation,
            player_hover=player_hover,
            enemy_hover=enemy_hover,
            last_player_shot=self.last_player_shot,
            last_bot_shot=self.last_bot_shot,
            bot_thinking=bot_thinking,
            muted=self.sound.muted,
        )
        if target is not self.screen:
            self.screen.fill(Palette.BG)
            self.screen.blit(target, (shake_x, shake_y))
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
