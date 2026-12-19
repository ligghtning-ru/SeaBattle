from __future__ import annotations

import pygame

from seabattle.ai import BotDifficulty, Heatmap
from seabattle.core import (
    COL_LABELS,
    Board,
    CellState,
    Coord,
    GameEngine,
    GamePhase,
    PlayerId,
    Ship,
)

from .effects import EffectManager
from .sketch import (
    build_notebook_spread,
    draw_heatmap_overlay,
    sketch_ghost_ship,
    sketch_highlighter,
    sketch_hit,
    sketch_mini_ship,
    sketch_miss,
    sketch_rect,
    sketch_ship,
    sketch_title_doodle,
    sketch_underline,
)
from .theme import (
    CELL_SIZE,
    ENEMY_GRID_RECT,
    PLAYER_GRID_RECT,
    Direction,
    Fonts,
    Palette,
)
from .widgets import InkButton

DIFFICULTY_LABELS: dict[BotDifficulty, str] = {
    BotDifficulty.EASY: "Easy",
    BotDifficulty.CLASSIC_V1: "Classic v1",
    BotDifficulty.MEDIUM: "Medium",
    BotDifficulty.HARD: "Hard",
}

DIFFICULTY_NOTES: dict[BotDifficulty, str] = {
    BotDifficulty.EASY: "Fast & casual · random shots",
    BotDifficulty.CLASSIC_V1: "Original v1 bot · steady pace",
    BotDifficulty.MEDIUM: "Probability grid · thoughtful",
    BotDifficulty.HARD: "Weighted map & smart fleet · slow thinker",
}


class NotebookRenderer:
    def __init__(self, fonts: Fonts) -> None:
        self.fonts = fonts
        self._spread = build_notebook_spread()

    def draw_menu(
        self,
        surface: pygame.Surface,
        mouse_pos: tuple[int, int],
        menu_buttons: list[InkButton],
    ) -> None:
        surface.blit(self._spread, (0, 0))

        title = self.fonts.title.render("SeaBattle", True, Palette.INK_BLUE)
        hl_rect = pygame.Rect(162, 148, title.get_width() + 18, 30)
        sketch_highlighter(surface, hl_rect, Palette.STICKY_YELLOW, alpha=140, seed=10)
        surface.blit(title, (168, 108))
        sketch_underline(surface, 168, 168 + title.get_width() + 18, 184, Palette.INK_BLUE, seed=12, double=True)

        tagline = self.fonts.body.render("pen & paper battleship", True, Palette.PENCIL)
        surface.blit(tagline, (172, 200))

        sketch_title_doodle(surface, pygame.Rect(148, 286, 520, 340))

        hint = self.fonts.small.render("F11 fullscreen  ·  M mute  ·  Esc quit", True, Palette.PENCIL)
        surface.blit(hint, (172, 756))

        heading = self.fonts.heading.render("Choose opponent", True, Palette.INK_DARK)
        surface.blit(heading, (800, 114))
        sketch_underline(surface, 800, 800 + heading.get_width() + 12, 154, Palette.INK_BLUE, seed=24, double=False)

        for button in menu_buttons:
            button.draw(surface, self.fonts.body_bold, self.fonts.small, button.contains(mouse_pos))

    def draw_game(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        difficulty: BotDifficulty,
        effects: EffectManager,
        mouse_pos: tuple[int, int],
        utility_buttons: list[InkButton],
        setup_buttons: list[InkButton],
        start_button: InkButton,
        finish_buttons: list[InkButton],
        heatmap_button: InkButton,
        heatmap: Heatmap | None,
        selected_length: int | None,
        placement_direction: Direction,
        player_hover: Coord | None,
        enemy_hover: Coord | None,
        last_player_shot: Coord | None,
        last_bot_shot: Coord | None,
        bot_thinking: bool,
        review_active: bool = False,
        review_step: int = 0,
        review_total: int = 0,
        review_boards: tuple[Board, Board] | None = None,
        review_caption: str = "",
        review_buttons: list[InkButton] | None = None,
    ) -> None:
        surface.blit(self._spread, (0, 0))

        in_review = review_active and review_boards is not None
        player_board = review_boards[0] if in_review else engine.board_for(PlayerId.PLAYER_ONE)
        enemy_board = review_boards[1] if in_review else engine.board_for(PlayerId.PLAYER_TWO)
        reveal_enemy = in_review or engine.phase is GamePhase.FINISHED

        left_title = self.fonts.heading.render("Your board", True, Palette.INK_DARK)
        surface.blit(left_title, (PLAYER_GRID_RECT.left, 58))
        sketch_underline(surface, PLAYER_GRID_RECT.left, PLAYER_GRID_RECT.left + left_title.get_width() + 8, 97, Palette.INK_BLUE, seed=31, double=True)

        if in_review:
            status_text = f"Review  {review_step} / {review_total}"
            status_color = Palette.INK_DARK
            status_fill = Palette.STICKY_YELLOW
        else:
            status_text, status_color, status_fill = self._status_badge(engine, bot_thinking, effects.pulse_time)
        self._draw_status_badge(surface, PLAYER_GRID_RECT.right - 220, 62, 220, status_text, status_color, status_fill)

        right_title = self.fonts.heading.render("Opponent", True, Palette.INK_DARK)
        surface.blit(right_title, (ENEMY_GRID_RECT.left, 58))
        diff_tag = self.fonts.small.render(f"({DIFFICULTY_LABELS[difficulty]})", True, Palette.PENCIL)
        surface.blit(diff_tag, (ENEMY_GRID_RECT.left + right_title.get_width() + 10, 72))
        sketch_underline(surface, ENEMY_GRID_RECT.left, ENEMY_GRID_RECT.left + right_title.get_width() + 8, 97, Palette.INK_BLUE, seed=37, double=True)

        for button in utility_buttons:
            button.draw(surface, self.fonts.small, self.fonts.tiny, button.contains(mouse_pos))

        self._draw_board(
            surface=surface,
            grid_rect=PLAYER_GRID_RECT,
            board=player_board,
            reveal_ships=True,
            is_setup=(not in_review and engine.phase is GamePhase.SETUP),
            selected_length=selected_length,
            placement_direction=placement_direction,
            hover_coord=player_hover if (not in_review and engine.phase is GamePhase.SETUP) else None,
            can_fire=False,
            last_shot=last_bot_shot,
            effects=effects,
            board_seed=100,
            heatmap=heatmap if in_review else None,
        )

        can_fire = (not in_review) and engine.phase is GamePhase.PLAYING and engine.current_turn is PlayerId.PLAYER_ONE
        self._draw_board(
            surface=surface,
            grid_rect=ENEMY_GRID_RECT,
            board=enemy_board,
            reveal_ships=reveal_enemy,
            faded_ships=reveal_enemy,
            is_setup=False,
            selected_length=None,
            placement_direction=placement_direction,
            hover_coord=enemy_hover if can_fire else None,
            can_fire=can_fire,
            last_shot=last_player_shot,
            effects=effects,
            board_seed=200,
            heatmap=None,
        )

        self._draw_left_footer(
            surface,
            engine,
            player_board,
            setup_buttons,
            heatmap_button,
            mouse_pos,
            show_heatmap_button=in_review,
        )
        self._draw_right_footer(
            surface,
            engine,
            start_button,
            finish_buttons,
            mouse_pos,
            review_active=in_review,
            review_caption=review_caption,
            review_buttons=review_buttons or [],
        )
        effects.draw(surface)

    def draw_arena(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        diff_one: BotDifficulty,
        diff_two: BotDifficulty,
        arena_wins: list[int],
        arena_paused: bool,
        effects: EffectManager,
        mouse_pos: tuple[int, int],
        utility_buttons: list[InkButton],
        setup_left_buttons: list[InkButton],
        setup_right_buttons: list[InkButton],
        play_left_buttons: list[InkButton],
        play_right_buttons: list[InkButton],
        finish_right_buttons: list[InkButton],
        bot_one_heatmap: Heatmap | None,
        bot_two_heatmap: Heatmap | None,
        last_bot_one_shot: Coord | None,
        last_bot_two_shot: Coord | None,
    ) -> None:
        surface.blit(self._spread, (0, 0))

        board_one = engine.board_for(PlayerId.PLAYER_ONE)
        board_two = engine.board_for(PlayerId.PLAYER_TWO)

        left_title = self.fonts.heading.render("Bot 1", True, Palette.INK_DARK)
        surface.blit(left_title, (PLAYER_GRID_RECT.left, 58))
        d1_tag = self.fonts.small.render(f"({DIFFICULTY_LABELS[diff_one]})", True, Palette.PENCIL)
        surface.blit(d1_tag, (PLAYER_GRID_RECT.left + left_title.get_width() + 10, 72))
        sketch_underline(surface, PLAYER_GRID_RECT.left, PLAYER_GRID_RECT.left + left_title.get_width() + 8, 97, Palette.INK_BLUE, seed=41, double=True)

        status_text, status_color, status_fill = self._arena_status_badge(engine, diff_one, diff_two, arena_paused)
        self._draw_status_badge(surface, PLAYER_GRID_RECT.right - 220, 62, 220, status_text, status_color, status_fill)

        right_title = self.fonts.heading.render("Bot 2", True, Palette.INK_DARK)
        surface.blit(right_title, (ENEMY_GRID_RECT.left, 58))
        d2_tag = self.fonts.small.render(f"({DIFFICULTY_LABELS[diff_two]})", True, Palette.PENCIL)
        surface.blit(d2_tag, (ENEMY_GRID_RECT.left + right_title.get_width() + 10, 72))
        sketch_underline(surface, ENEMY_GRID_RECT.left, ENEMY_GRID_RECT.left + right_title.get_width() + 8, 97, Palette.INK_BLUE, seed=43, double=True)

        for button in utility_buttons:
            button.draw(surface, self.fonts.small, self.fonts.tiny, button.contains(mouse_pos))

        self._draw_board(
            surface=surface,
            grid_rect=PLAYER_GRID_RECT,
            board=board_one,
            reveal_ships=True,
            is_setup=False,
            selected_length=None,
            placement_direction=Direction.RIGHT,
            hover_coord=None,
            can_fire=False,
            last_shot=last_bot_two_shot,
            effects=effects,
            board_seed=100,
            heatmap=bot_two_heatmap,
        )

        self._draw_board(
            surface=surface,
            grid_rect=ENEMY_GRID_RECT,
            board=board_two,
            reveal_ships=True,
            is_setup=False,
            selected_length=None,
            placement_direction=Direction.RIGHT,
            hover_coord=None,
            can_fire=False,
            last_shot=last_bot_one_shot,
            effects=effects,
            board_seed=200,
            heatmap=bot_one_heatmap,
        )

        if engine.phase is GamePhase.SETUP:
            p1_label = self.fonts.small.render("Pick Bot 1:", True, Palette.PENCIL)
            surface.blit(p1_label, (PLAYER_GRID_RECT.left, 650))
            for button in setup_left_buttons:
                button.draw(surface, self.fonts.small, self.fonts.tiny, button.contains(mouse_pos))
            if sum(arena_wins) > 0:
                score_note = self.fonts.small.render(
                    f"Score: {arena_wins[0]} - {arena_wins[1]}",
                    True,
                    Palette.INK_DARK,
                )
                surface.blit(score_note, (520, 746))

            p2_label = self.fonts.small.render("Pick Bot 2:", True, Palette.PENCIL)
            surface.blit(p2_label, (ENEMY_GRID_RECT.left, 650))
            for button in setup_right_buttons:
                button.draw(surface, self.fonts.small, self.fonts.tiny, button.contains(mouse_pos))
        elif engine.phase is GamePhase.PLAYING:
            self._draw_ship_strip(surface, PLAYER_GRID_RECT.left, 658, board_one, seed_base=500)
            left_stat = self.fonts.body.render(
                f"Bot 2 shots: {board_one.fired_shots_count}  ·  {arena_wins[0]}-{arena_wins[1]}",
                True,
                Palette.INK_DARK,
            )
            surface.blit(left_stat, (PLAYER_GRID_RECT.left, 746))
            for button in play_left_buttons:
                button.draw(surface, self.fonts.small, self.fonts.tiny, button.contains(mouse_pos))

            self._draw_ship_strip(surface, ENEMY_GRID_RECT.left, 658, board_two, seed_base=600)
            right_stat = self.fonts.small.render(f"Bot 1 shots: {board_two.fired_shots_count}", True, Palette.INK_DARK)
            surface.blit(right_stat, (ENEMY_GRID_RECT.left, 710))
            for button in play_right_buttons:
                button.draw(surface, self.fonts.small, self.fonts.tiny, button.contains(mouse_pos))
        else:
            self._draw_ship_strip(surface, PLAYER_GRID_RECT.left, 658, board_one, seed_base=500)
            left_stat = self.fonts.body.render(f"Bot 2 shots: {board_one.fired_shots_count}", True, Palette.INK_DARK)
            surface.blit(left_stat, (PLAYER_GRID_RECT.left, 746))
            for button in play_left_buttons:
                button.draw(surface, self.fonts.small, self.fonts.tiny, button.contains(mouse_pos))

            if engine.winner is PlayerId.PLAYER_ONE:
                winner_text = f"{DIFFICULTY_LABELS[diff_one]} (Bot 1) wins in {board_two.fired_shots_count} shots!"
            else:
                winner_text = f"{DIFFICULTY_LABELS[diff_two]} (Bot 2) wins in {board_one.fired_shots_count} shots!"
            win_surf = self.fonts.heading.render(winner_text, True, Palette.INK_GREEN)
            surface.blit(win_surf, (ENEMY_GRID_RECT.left, 650))

            score_surf = self.fonts.body.render(
                f"{DIFFICULTY_LABELS[diff_one]}  {arena_wins[0]} - {arena_wins[1]}  {DIFFICULTY_LABELS[diff_two]}",
                True,
                Palette.INK_DARK,
            )
            surface.blit(score_surf, (ENEMY_GRID_RECT.left, 692))
            for button in finish_right_buttons:
                button.draw(surface, self.fonts.body_bold, self.fonts.tiny, button.contains(mouse_pos))

        effects.draw(surface)

    def _draw_status_badge(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        width: int,
        text: str,
        color: tuple[int, int, int],
        fill: tuple[int, int, int],
    ) -> None:
        badge_rect = pygame.Rect(x, y, width, 36)
        pygame.draw.rect(surface, Palette.CARD_SHADOW, badge_rect.move(3, 3), border_radius=3)
        pygame.draw.rect(surface, fill, badge_rect, border_radius=3)
        sketch_rect(surface, badge_rect, color, width=2, seed=55, overshoot=1)
        status_surf = self.fonts.body_bold.render(text, True, color)
        surface.blit(status_surf, status_surf.get_rect(center=badge_rect.center))

    def _draw_board(
        self,
        surface: pygame.Surface,
        grid_rect: pygame.Rect,
        board: Board,
        reveal_ships: bool,
        is_setup: bool,
        selected_length: int | None,
        placement_direction: Direction,
        hover_coord: Coord | None,
        can_fire: bool,
        last_shot: Coord | None,
        effects: EffectManager,
        board_seed: int,
        heatmap: Heatmap | None,
        faded_ships: bool = False,
    ) -> None:
        for col in range(board.size):
            col_surf = self.fonts.coord.render(COL_LABELS[col], True, Palette.PENCIL)
            cx = grid_rect.left + col * CELL_SIZE + CELL_SIZE // 2
            surface.blit(col_surf, col_surf.get_rect(center=(cx, grid_rect.top - 16)))

        for row in range(board.size):
            row_surf = self.fonts.coord.render(str(row + 1), True, Palette.PENCIL)
            cy = grid_rect.top + row * CELL_SIZE + CELL_SIZE // 2
            surface.blit(row_surf, row_surf.get_rect(midright=(grid_rect.left - 12, cy)))

        tint = pygame.Surface(grid_rect.size, pygame.SRCALPHA)
        tint.fill((*Palette.BOARD_TINT, 135))
        surface.blit(tint, grid_rect.topleft)

        for i in range(1, board.size):
            x = grid_rect.left + i * CELL_SIZE
            y = grid_rect.top + i * CELL_SIZE
            pygame.draw.line(surface, (138, 168, 206), (x, grid_rect.top), (x, grid_rect.bottom), 1)
            pygame.draw.line(surface, (138, 168, 206), (grid_rect.left, y), (grid_rect.right, y), 1)

        sketch_rect(surface, grid_rect, Palette.INK_DARK, width=3, seed=board_seed, overshoot=3)

        if reveal_ships:
            for ship in board.ships:
                if ship.is_sunk:
                    sketch_ship(surface, grid_rect, ship, cell_size=CELL_SIZE, sunk=True)
                else:
                    sketch_ship(surface, grid_rect, ship, cell_size=CELL_SIZE, faded=faded_ships)
        else:
            for ship in board.sunk_ships:
                sketch_ship(surface, grid_rect, ship, cell_size=CELL_SIZE, sunk=True)

        if heatmap is not None:
            draw_heatmap_overlay(
                surface=surface,
                grid_rect=grid_rect,
                heatmap=heatmap,
                board=board,
                font=self.fonts.tiny,
                reveal_ships=reveal_ships,
                cell_size=CELL_SIZE,
            )

        if is_setup and hover_coord is not None:
            existing = board.ship_at(hover_coord)
            if existing is not None:
                self._highlight_existing_ship(surface, grid_rect, existing)
            elif selected_length is not None:
                origin, orientation = placement_direction.resolve_placement(hover_coord, selected_length)
                valid = board.can_place_ship(selected_length, origin, orientation)
                ghost = Ship(length=selected_length, origin=origin, orientation=orientation)
                sketch_ghost_ship(
                    surface,
                    grid_rect,
                    ghost,
                    (hover_coord.row, hover_coord.col),
                    placement_direction,
                    valid,
                    cell_size=CELL_SIZE,
                )

        if can_fire and hover_coord is not None:
            if board.cell_state(hover_coord, reveal_ships=False) is CellState.UNKNOWN:
                cell_rect = pygame.Rect(
                    grid_rect.left + hover_coord.col * CELL_SIZE,
                    grid_rect.top + hover_coord.row * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                )
                sketch_highlighter(surface, cell_rect.inflate(-6, -6), Palette.HIGHLIGHT_YELLOW, alpha=110, seed=hover_coord.row * 17 + hover_coord.col)
                self._draw_target_corners(surface, cell_rect.inflate(-6, -6), Palette.INK_BLUE)

        for row in range(board.size):
            for col in range(board.size):
                coord = Coord(row, col)
                state = board.cell_state(coord, reveal_ships=reveal_ships)
                cell_rect = pygame.Rect(
                    grid_rect.left + col * CELL_SIZE,
                    grid_rect.top + row * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                )
                cell_seed = board_seed + row * 19 + col * 7
                if state is CellState.MISS:
                    sketch_miss(surface, cell_rect, seed=cell_seed)
                elif state in (CellState.HIT, CellState.SUNK):
                    progress = effects.hit_progress(cell_rect)
                    sketch_hit(surface, cell_rect, seed=cell_seed, progress=progress)

        if last_shot is not None:
            last_rect = pygame.Rect(
                grid_rect.left + last_shot.col * CELL_SIZE,
                grid_rect.top + last_shot.row * CELL_SIZE,
                CELL_SIZE,
                CELL_SIZE,
            )
            pygame.draw.circle(surface, Palette.PENCIL, last_rect.center, 21, width=1)

    @staticmethod
    def _highlight_existing_ship(surface: pygame.Surface, grid_rect: pygame.Rect, ship: Ship) -> None:
        xs = [c.col for c in ship.cells]
        ys = [c.row for c in ship.cells]
        rect = pygame.Rect(
            grid_rect.left + min(xs) * CELL_SIZE + 3,
            grid_rect.top + min(ys) * CELL_SIZE + 3,
            (max(xs) - min(xs) + 1) * CELL_SIZE - 6,
            (max(ys) - min(ys) + 1) * CELL_SIZE - 6,
        )
        sketch_highlighter(surface, rect, Palette.HIGHLIGHT_YELLOW, alpha=95, seed=311)

    @staticmethod
    def _draw_target_corners(
        surface: pygame.Surface,
        rect: pygame.Rect,
        color: tuple[int, int, int],
    ) -> None:
        arm = 9
        l, t, r, b = rect.left, rect.top, rect.right, rect.bottom
        pygame.draw.line(surface, color, (l, t), (l + arm, t), 2)
        pygame.draw.line(surface, color, (l, t), (l, t + arm), 2)
        pygame.draw.line(surface, color, (r, t), (r - arm, t), 2)
        pygame.draw.line(surface, color, (r, t), (r, t + arm), 2)
        pygame.draw.line(surface, color, (l, b), (l + arm, b), 2)
        pygame.draw.line(surface, color, (l, b), (l, b - arm), 2)
        pygame.draw.line(surface, color, (r, b), (r - arm, b), 2)
        pygame.draw.line(surface, color, (r, b), (r, b - arm), 2)

    def _draw_left_footer(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        player_board: Board,
        setup_buttons: list[InkButton],
        heatmap_button: InkButton,
        mouse_pos: tuple[int, int],
        *,
        show_heatmap_button: bool = False,
    ) -> None:
        if engine.phase is GamePhase.SETUP and not show_heatmap_button:
            for button in setup_buttons:
                button.draw(surface, self.fonts.body_bold, self.fonts.tiny, button.contains(mouse_pos))
            return

        self._draw_ship_strip(surface, PLAYER_GRID_RECT.left, 658, player_board, seed_base=500)
        stat = self.fonts.body.render(f"Bot shots: {player_board.fired_shots_count}", True, Palette.INK_DARK)
        surface.blit(stat, (PLAYER_GRID_RECT.left, 746))
        if show_heatmap_button:
            heatmap_button.draw(surface, self.fonts.small, self.fonts.tiny, heatmap_button.contains(mouse_pos))

    def _draw_right_footer(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        start_button: InkButton,
        finish_buttons: list[InkButton],
        mouse_pos: tuple[int, int],
        *,
        review_active: bool = False,
        review_caption: str = "",
        review_buttons: list[InkButton] | None = None,
    ) -> None:
        if review_active:
            cap_surf = self.fonts.body_bold.render(review_caption, True, Palette.INK_DARK)
            surface.blit(cap_surf, (ENEMY_GRID_RECT.left, 654))
            hint = self.fonts.small.render("Use Left / Right arrows to step through the match", True, Palette.PENCIL)
            surface.blit(hint, (ENEMY_GRID_RECT.left, 688))
            for button in review_buttons or []:
                button.draw(surface, self.fonts.small, self.fonts.tiny, button.contains(mouse_pos))
            return

        if engine.phase is GamePhase.SETUP:
            tip1 = self.fonts.small.render("Click grid to place  ·  R or right-click rotates (4 ways)", True, Palette.PENCIL)
            tip2 = self.fonts.small.render("Click a placed ship to remove and move it", True, Palette.PENCIL_LIGHT)
            surface.blit(tip1, (ENEMY_GRID_RECT.left, 658))
            surface.blit(tip2, (ENEMY_GRID_RECT.left, 684))
            start_button.draw(surface, self.fonts.body_bold, self.fonts.tiny, start_button.contains(mouse_pos))
            return

        enemy_board = engine.board_for(PlayerId.PLAYER_TWO)
        if engine.phase is GamePhase.FINISHED:
            if engine.winner is PlayerId.PLAYER_ONE:
                text = f"You win in {enemy_board.fired_shots_count} shots!"
                color = Palette.INK_GREEN
            else:
                text = f"Bot wins in {engine.board_for(PlayerId.PLAYER_ONE).fired_shots_count} shots"
                color = Palette.INK_RED
            res_surf = self.fonts.heading.render(text, True, color)
            surface.blit(res_surf, (ENEMY_GRID_RECT.left, 660))
            for button in finish_buttons:
                button.draw(surface, self.fonts.body_bold, self.fonts.tiny, button.contains(mouse_pos))
            return

        self._draw_ship_strip(surface, ENEMY_GRID_RECT.left, 658, enemy_board, seed_base=600)
        stat = self.fonts.body.render(f"Your shots: {enemy_board.fired_shots_count}", True, Palette.INK_DARK)
        surface.blit(stat, (ENEMY_GRID_RECT.left, 746))

    @staticmethod
    def _draw_ship_strip(
        surface: pygame.Surface,
        x: int,
        y: int,
        board: Board,
        seed_base: int,
    ) -> None:
        alive_by_len: dict[int, int] = {}
        total_by_len: dict[int, int] = {}
        for ship in board.ships:
            total_by_len[ship.length] = total_by_len.get(ship.length, 0) + 1
            if not ship.is_sunk:
                alive_by_len[ship.length] = alive_by_len.get(ship.length, 0) + 1

        px = x
        py = y
        for length in (4, 3, 2, 1):
            total = total_by_len.get(length, 0)
            alive = alive_by_len.get(length, 0)
            for idx in range(total):
                is_sunk = idx >= alive
                w = sketch_mini_ship(
                    surface,
                    px,
                    py,
                    length,
                    seg_size=15,
                    color=Palette.INK_RED if is_sunk else Palette.INK_BLUE,
                    crossed=is_sunk,
                    seed=seed_base + length * 17 + idx * 7,
                )
                px += w + 18
            if length == 3:
                px = x
                py += 34

    @staticmethod
    def _status_badge(
        engine: GameEngine,
        bot_thinking: bool,
        pulse_time: float,
    ) -> tuple[str, tuple[int, int, int], tuple[int, int, int]]:
        if engine.phase is GamePhase.SETUP:
            p1 = engine.board_for(PlayerId.PLAYER_ONE)
            if p1.is_fleet_complete:
                return ("All ships placed", Palette.INK_GREEN, Palette.STICKY_GREEN)
            left = len(p1.fleet_spec) - len(p1.ships)
            return (f"Place ships ({left} left)", Palette.INK_BLUE, Palette.CARD_PAPER)
        if engine.phase is GamePhase.FINISHED:
            if engine.winner is PlayerId.PLAYER_ONE:
                return ("You win!", Palette.INK_GREEN, Palette.STICKY_GREEN)
            return ("Bot wins", Palette.INK_RED, Palette.STICKY_RED)
        if bot_thinking or engine.current_turn is PlayerId.PLAYER_TWO:
            dots = "." * (int(pulse_time * 2.5) % 3 + 1)
            return (f"Bot is thinking{dots}", Palette.INK_DARK, Palette.STICKY_YELLOW)
        return ("Your turn", Palette.INK_GREEN, Palette.STICKY_GREEN)

    @staticmethod
    def _arena_status_badge(
        engine: GameEngine,
        diff_one: BotDifficulty,
        diff_two: BotDifficulty,
        paused: bool,
    ) -> tuple[str, tuple[int, int, int], tuple[int, int, int]]:
        if engine.phase is GamePhase.SETUP:
            return ("Ready", Palette.INK_BLUE, Palette.CARD_PAPER)
        if engine.phase is GamePhase.FINISHED:
            if engine.winner is PlayerId.PLAYER_ONE:
                return (f"{DIFFICULTY_LABELS[diff_one]} wins!", Palette.INK_GREEN, Palette.STICKY_GREEN)
            return (f"{DIFFICULTY_LABELS[diff_two]} wins!", Palette.INK_GREEN, Palette.STICKY_GREEN)
        if paused:
            return ("Paused", Palette.INK_DARK, Palette.STICKY_YELLOW)
        if engine.current_turn is PlayerId.PLAYER_ONE:
            return ("Bot 1 turn", Palette.INK_BLUE, Palette.STICKY_BLUE)
        return ("Bot 2 turn", Palette.INK_DARK, Palette.STICKY_YELLOW)
