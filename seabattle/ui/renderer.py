from __future__ import annotations

import math

import pygame

from seabattle.ai import BotDifficulty
from seabattle.core import (
    COL_LABELS,
    Board,
    CellState,
    Coord,
    GameEngine,
    GamePhase,
    Orientation,
    PlayerId,
    Ship,
    ShotOutcome,
    ShotRecord,
)

from .effects import EffectManager
from .theme import (
    BOTTOM_BAR_RECT,
    CELL_SIZE,
    CENTER_CARD_RECT,
    ENEMY_CARD_RECT,
    ENEMY_GRID_RECT,
    HEADER_RECT,
    PLAYER_CARD_RECT,
    PLAYER_GRID_RECT,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    Fonts,
    Palette,
)
from .widgets import Button

DIFFICULTY_LABELS: dict[BotDifficulty, str] = {
    BotDifficulty.EASY: "Easy",
    BotDifficulty.CLASSIC_V1: "Classic v1",
    BotDifficulty.MEDIUM: "Medium",
    BotDifficulty.HARD: "Hard",
}


class GameRenderer:
    def __init__(self, fonts: Fonts) -> None:
        self.fonts = fonts
        self._bg_surface = self._build_background()

    def _build_background(self) -> pygame.Surface:
        surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        surface.fill(Palette.BG)
        for x in range(0, WINDOW_WIDTH, 32):
            pygame.draw.line(surface, Palette.BG_GRID, (x, 0), (x, WINDOW_HEIGHT), 1)
        for y in range(0, WINDOW_HEIGHT, 32):
            pygame.draw.line(surface, Palette.BG_GRID, (0, y), (WINDOW_WIDTH, y), 1)
        return surface

    def draw_frame(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        difficulty: BotDifficulty,
        effects: EffectManager,
        mouse_pos: tuple[int, int],
        header_buttons: list[Button],
        setup_buttons: list[Button],
        finish_buttons: list[Button],
        selected_length: int | None,
        placement_orientation: Orientation,
        player_hover: Coord | None,
        enemy_hover: Coord | None,
        last_player_shot: Coord | None,
        last_bot_shot: Coord | None,
        bot_thinking: bool,
        muted: bool,
    ) -> None:
        surface.blit(self._bg_surface, (0, 0))
        self._draw_header(surface, effects.radar_angle, header_buttons, mouse_pos, effects.pulse_time)

        player_board = engine.board_for(PlayerId.PLAYER_ONE)
        enemy_board = engine.board_for(PlayerId.PLAYER_TWO)
        reveal_enemy = engine.phase is GamePhase.FINISHED

        player_active = engine.phase is GamePhase.SETUP or (
            engine.phase is GamePhase.PLAYING and engine.current_turn is PlayerId.PLAYER_TWO
        )
        enemy_active = engine.phase is GamePhase.PLAYING and engine.current_turn is PlayerId.PLAYER_ONE

        player_sub = (
            f"{len(player_board.ships)}/{len(player_board.fleet_spec)} DEPLOYED"
            if engine.phase is GamePhase.SETUP
            else f"{len(player_board.remaining_ships)} SHIPS LEFT"
        )
        enemy_sub = (
            "STANDBY"
            if engine.phase is GamePhase.SETUP
            else f"{len(enemy_board.remaining_ships)} LEFT  //  {DIFFICULTY_LABELS[difficulty].upper()}"
        )

        self._draw_board_card(
            surface=surface,
            card_rect=PLAYER_CARD_RECT,
            grid_rect=PLAYER_GRID_RECT,
            title="YOUR FLEET",
            subtitle=player_sub,
            board=player_board,
            reveal_ships=True,
            active_border=Palette.ACCENT_AMBER if (player_active and engine.phase is GamePhase.PLAYING) else (
                Palette.ACCENT_CYAN if player_active else None
            ),
            last_shot=last_bot_shot,
            hover_coord=player_hover if engine.phase is GamePhase.SETUP else None,
            is_setup_board=engine.phase is GamePhase.SETUP,
            selected_length=selected_length,
            placement_orientation=placement_orientation,
            can_fire=False,
            show_scan=False,
            effects=effects,
        )

        self._draw_board_card(
            surface=surface,
            card_rect=ENEMY_CARD_RECT,
            grid_rect=ENEMY_GRID_RECT,
            title="ENEMY WATERS",
            subtitle=enemy_sub,
            board=enemy_board,
            reveal_ships=reveal_enemy,
            active_border=Palette.ACCENT_CYAN if enemy_active else None,
            last_shot=last_player_shot,
            hover_coord=enemy_hover if enemy_active else None,
            is_setup_board=False,
            selected_length=None,
            placement_orientation=placement_orientation,
            can_fire=enemy_active,
            show_scan=engine.phase is GamePhase.PLAYING,
            effects=effects,
        )

        self._draw_center_panel(surface, engine, difficulty, bot_thinking, effects.pulse_time)
        self._draw_bottom_bar(
            surface=surface,
            engine=engine,
            setup_buttons=setup_buttons,
            finish_buttons=finish_buttons,
            mouse_pos=mouse_pos,
            pulse=effects.pulse_time,
            placement_orientation=placement_orientation,
            muted=muted,
        )
        effects.draw(surface)

    def _draw_header(
        self,
        surface: pygame.Surface,
        radar_angle: float,
        buttons: list[Button],
        mouse_pos: tuple[int, int],
        pulse: float,
    ) -> None:
        pygame.draw.rect(surface, Palette.HEADER_BG, HEADER_RECT)
        pygame.draw.line(
            surface,
            Palette.CARD_BORDER,
            (0, HEADER_RECT.bottom - 1),
            (WINDOW_WIDTH, HEADER_RECT.bottom - 1),
            1,
        )
        self._draw_radar_dial(surface, (44, 29), 18, radar_angle)

        title = self.fonts.title.render("SEABATTLE", True, Palette.TEXT_PRIMARY)
        sub = self.fonts.subtitle.render("V2.0  //  TACTICAL COMMAND", True, Palette.ACCENT_CYAN)
        surface.blit(title, (74, 8))
        surface.blit(sub, (75, 34))

        ai_label = self.fonts.mono_small.render("AI LEVEL", True, Palette.TEXT_MUTED)
        surface.blit(ai_label, (618, 22))

        pygame.draw.line(surface, Palette.CARD_BORDER, (1032, 14), (1032, 44), 1)
        for button in buttons:
            button.draw(surface, self.fonts.small, self.fonts.mono_small, button.contains(mouse_pos), pulse)

    def _draw_radar_dial(
        self,
        surface: pygame.Surface,
        center: tuple[int, int],
        radius: int,
        angle: float,
    ) -> None:
        cx, cy = center
        dial = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
        mid = radius + 2
        pygame.draw.circle(dial, (8, 26, 38, 255), (mid, mid), radius)
        pygame.draw.circle(dial, (*Palette.ACCENT_CYAN, 170), (mid, mid), radius, 1)
        pygame.draw.circle(dial, (*Palette.ACCENT_CYAN, 90), (mid, mid), int(radius * 0.62), 1)
        pygame.draw.line(dial, (*Palette.ACCENT_CYAN, 55), (mid - radius, mid), (mid + radius, mid), 1)
        pygame.draw.line(dial, (*Palette.ACCENT_CYAN, 55), (mid, mid - radius), (mid, mid + radius), 1)

        steps = 10
        sweep_span = 0.85
        for i in range(steps):
            a0 = angle - sweep_span * (i + 1) / steps
            a1 = angle - sweep_span * i / steps
            alpha = int(95 * (1.0 - i / steps))
            pts = [
                (mid, mid),
                (mid + math.cos(a0) * (radius - 1), mid + math.sin(a0) * (radius - 1)),
                (mid + math.cos(a1) * (radius - 1), mid + math.sin(a1) * (radius - 1)),
            ]
            pygame.draw.polygon(dial, (*Palette.ACCENT_GREEN, alpha), pts)

        tip_x = mid + math.cos(angle) * (radius - 1)
        tip_y = mid + math.sin(angle) * (radius - 1)
        pygame.draw.line(dial, Palette.ACCENT_GREEN, (mid, mid), (tip_x, tip_y), 2)

        blip_angle = 2.1
        blip_diff = (angle - blip_angle) % math.tau
        if blip_diff < 2.2:
            blip_alpha = int(240 * (1.0 - blip_diff / 2.2))
            bx = mid + int(math.cos(blip_angle) * radius * 0.52)
            by = mid + int(math.sin(blip_angle) * radius * 0.52)
            pygame.draw.circle(dial, (*Palette.ACCENT_GREEN, blip_alpha), (bx, by), 2)

        surface.blit(dial, (cx - mid, cy - mid))

    def _draw_board_card(
        self,
        surface: pygame.Surface,
        card_rect: pygame.Rect,
        grid_rect: pygame.Rect,
        title: str,
        subtitle: str,
        board: Board,
        reveal_ships: bool,
        active_border: tuple[int, int, int] | None,
        last_shot: Coord | None,
        hover_coord: Coord | None,
        is_setup_board: bool,
        selected_length: int | None,
        placement_orientation: Orientation,
        can_fire: bool,
        show_scan: bool,
        effects: EffectManager,
    ) -> None:
        pygame.draw.rect(surface, Palette.CARD_BG, card_rect, border_radius=12)
        border_color = active_border if active_border is not None else Palette.CARD_BORDER
        pygame.draw.rect(surface, border_color, card_rect, width=2 if active_border else 1, border_radius=12)

        title_surf = self.fonts.heading.render(title, True, Palette.TEXT_PRIMARY)
        sub_surf = self.fonts.mono_small.render(subtitle, True, active_border or Palette.TEXT_SECONDARY)
        surface.blit(title_surf, (card_rect.x + 18, card_rect.y + 12))
        surface.blit(sub_surf, (card_rect.right - sub_surf.get_width() - 18, card_rect.y + 15))

        for col in range(board.size):
            col_surf = self.fonts.mono_small.render(COL_LABELS[col], True, Palette.TEXT_MUTED)
            cx = grid_rect.x + col * CELL_SIZE + CELL_SIZE // 2
            surface.blit(col_surf, col_surf.get_rect(center=(cx, grid_rect.y - 12)))

        for row in range(board.size):
            row_surf = self.fonts.mono_small.render(str(row + 1), True, Palette.TEXT_MUTED)
            cy = grid_rect.y + row * CELL_SIZE + CELL_SIZE // 2
            surface.blit(row_surf, row_surf.get_rect(midright=(grid_rect.x - 10, cy)))

        for row in range(board.size):
            for col in range(board.size):
                rect = pygame.Rect(
                    grid_rect.x + col * CELL_SIZE,
                    grid_rect.y + row * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                )
                color = Palette.WATER if (row + col) % 2 == 0 else Palette.WATER_ALT
                pygame.draw.rect(surface, color, rect)

        for row in range(board.size + 1):
            y = grid_rect.y + row * CELL_SIZE
            pygame.draw.line(surface, Palette.GRID_LINE, (grid_rect.x, y), (grid_rect.right, y), 1)
        for col in range(board.size + 1):
            x = grid_rect.x + col * CELL_SIZE
            pygame.draw.line(surface, Palette.GRID_LINE, (x, grid_rect.y), (x, grid_rect.bottom), 1)

        if show_scan:
            scan_y = grid_rect.y + int((effects.pulse_time * 72.0) % grid_rect.height)
            scan = pygame.Surface((grid_rect.width, 28), pygame.SRCALPHA)
            for dy in range(28):
                alpha = int(14 * (dy / 28))
                pygame.draw.line(scan, (*Palette.ACCENT_CYAN, alpha), (0, dy), (grid_rect.width, dy))
            clipped_h = min(28, grid_rect.bottom - scan_y)
            if clipped_h > 0:
                surface.blit(scan, (grid_rect.x, scan_y), pygame.Rect(0, 0, grid_rect.width, clipped_h))

        visible_ships = board.ships if reveal_ships else board.sunk_ships
        for ship in visible_ships:
            self._draw_ship_hull(surface, grid_rect, ship)

        if is_setup_board and hover_coord is not None and selected_length is not None:
            self._draw_ghost_ship(
                surface,
                grid_rect,
                board,
                selected_length,
                hover_coord,
                placement_orientation,
            )
        elif is_setup_board and hover_coord is not None and board.ship_at(hover_coord) is not None:
            hovered_ship = board.ship_at(hover_coord)
            if hovered_ship is not None:
                hull = self._ship_rect(grid_rect, hovered_ship).inflate(2, 2)
                pygame.draw.rect(surface, Palette.ACCENT_AMBER, hull, width=2, border_radius=12)

        for row in range(board.size):
            for col in range(board.size):
                coord = Coord(row, col)
                state = board.cell_state(coord, reveal_ships=reveal_ships)
                cell_rect = pygame.Rect(
                    grid_rect.x + col * CELL_SIZE,
                    grid_rect.y + row * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                )
                if state is CellState.MISS:
                    self._draw_miss_marker(surface, cell_rect)
                elif state is CellState.HIT:
                    self._draw_hit_marker(surface, cell_rect, sunk=False)
                elif state is CellState.SUNK:
                    self._draw_hit_marker(surface, cell_rect, sunk=True)

        if can_fire and hover_coord is not None:
            state = board.cell_state(hover_coord, reveal_ships=False)
            if state is CellState.UNKNOWN:
                cell_rect = pygame.Rect(
                    grid_rect.x + hover_coord.col * CELL_SIZE,
                    grid_rect.y + hover_coord.row * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                )
                overlay = pygame.Surface(cell_rect.size, pygame.SRCALPHA)
                overlay.fill((*Palette.ACCENT_CYAN, 42))
                surface.blit(overlay, cell_rect.topleft)
                self._draw_brackets(surface, cell_rect.inflate(-4, -4), Palette.ACCENT_CYAN, 2, 8)
                cx, cy = cell_rect.center
                pygame.draw.line(surface, Palette.ACCENT_CYAN, (cx - 5, cy), (cx + 5, cy), 1)
                pygame.draw.line(surface, Palette.ACCENT_CYAN, (cx, cy - 5), (cx, cy + 5), 1)

        if last_shot is not None:
            last_rect = pygame.Rect(
                grid_rect.x + last_shot.col * CELL_SIZE,
                grid_rect.y + last_shot.row * CELL_SIZE,
                CELL_SIZE,
                CELL_SIZE,
            )
            pulse_color = Palette.ACCENT_AMBER if (0.5 + 0.5 * math.sin(effects.pulse_time * 5.0)) > 0.35 else Palette.TEXT_PRIMARY
            self._draw_brackets(surface, last_rect.inflate(-2, -2), pulse_color, 2, 7)

        pygame.draw.rect(surface, Palette.GRID_LINE, grid_rect, width=1)

    @staticmethod
    def _ship_rect(grid_rect: pygame.Rect, ship: Ship) -> pygame.Rect:
        pad = 5
        if ship.orientation is Orientation.HORIZONTAL:
            return pygame.Rect(
                grid_rect.x + ship.origin.col * CELL_SIZE + pad,
                grid_rect.y + ship.origin.row * CELL_SIZE + pad,
                ship.length * CELL_SIZE - pad * 2,
                CELL_SIZE - pad * 2,
            )
        return pygame.Rect(
            grid_rect.x + ship.origin.col * CELL_SIZE + pad,
            grid_rect.y + ship.origin.row * CELL_SIZE + pad,
            CELL_SIZE - pad * 2,
            ship.length * CELL_SIZE - pad * 2,
        )

    def _draw_ship_hull(self, surface: pygame.Surface, grid_rect: pygame.Rect, ship: Ship) -> None:
        rect = self._ship_rect(grid_rect, ship)
        fill = Palette.SUNK_FILL if ship.is_sunk else Palette.SHIP_FILL
        border = Palette.SUNK_BORDER if ship.is_sunk else Palette.SHIP_BORDER
        highlight = (168, 48, 48) if ship.is_sunk else Palette.SHIP_HIGHLIGHT
        deck = (92, 22, 22) if ship.is_sunk else Palette.SHIP_DECK

        pygame.draw.rect(surface, fill, rect, border_radius=12)
        inset = rect.inflate(-6, -6)
        if inset.width > 4 and inset.height > 4:
            pygame.draw.rect(surface, deck, inset, border_radius=8)
            if ship.orientation is Orientation.HORIZONTAL:
                pygame.draw.line(surface, highlight, (inset.x + 6, inset.y + 3), (inset.right - 6, inset.y + 3), 2)
            else:
                pygame.draw.line(surface, highlight, (inset.x + 3, inset.y + 6), (inset.x + 3, inset.bottom - 6), 2)

        for cell in ship.cells:
            cx = grid_rect.x + cell.col * CELL_SIZE + CELL_SIZE // 2
            cy = grid_rect.y + cell.row * CELL_SIZE + CELL_SIZE // 2
            pygame.draw.circle(surface, border if not ship.is_sunk else (185, 65, 65), (cx, cy), 4, width=1)

        pygame.draw.rect(surface, border, rect, width=2, border_radius=12)

    def _draw_ghost_ship(
        self,
        surface: pygame.Surface,
        grid_rect: pygame.Rect,
        board: Board,
        length: int,
        origin: Coord,
        orientation: Orientation,
    ) -> None:
        valid = board.can_place_ship(length, origin, orientation)
        color = Palette.GHOST_OK if valid else Palette.GHOST_BAD
        ghost_ship = Ship(length=length, origin=origin, orientation=orientation)
        rect = self._ship_rect(grid_rect, ghost_ship)
        clipped = rect.clip(grid_rect)
        if clipped.width <= 0 or clipped.height <= 0:
            return
        overlay = pygame.Surface(clipped.size, pygame.SRCALPHA)
        pygame.draw.rect(overlay, (*color, 90), overlay.get_rect(), border_radius=10)
        pygame.draw.rect(overlay, (*color, 220), overlay.get_rect(), width=2, border_radius=10)
        surface.blit(overlay, clipped.topleft)

    def _draw_miss_marker(self, surface: pygame.Surface, cell_rect: pygame.Rect) -> None:
        cx, cy = cell_rect.center
        pygame.draw.circle(surface, Palette.MISS_AUTO, (cx, cy), 7, width=1)
        pygame.draw.circle(surface, Palette.MISS_RING, (cx, cy), 3)

    def _draw_hit_marker(self, surface: pygame.Surface, cell_rect: pygame.Rect, *, sunk: bool) -> None:
        cx, cy = cell_rect.center
        if not sunk:
            glow = pygame.Surface(cell_rect.size, pygame.SRCALPHA)
            pygame.draw.rect(glow, (*Palette.HIT_FILL, 85), glow.get_rect().inflate(-6, -6), border_radius=6)
            surface.blit(glow, cell_rect.topleft)
        cross_color = (252, 165, 165) if sunk else Palette.HIT_CORE
        shadow_color = (127, 29, 29) if sunk else Palette.HIT_FILL
        pad = 11
        pygame.draw.line(surface, shadow_color, (cx - pad, cy - pad), (cx + pad, cy + pad), 5)
        pygame.draw.line(surface, shadow_color, (cx + pad, cy - pad), (cx - pad, cy + pad), 5)
        pygame.draw.line(surface, cross_color, (cx - pad, cy - pad), (cx + pad, cy + pad), 2)
        pygame.draw.line(surface, cross_color, (cx + pad, cy - pad), (cx - pad, cy + pad), 2)

    @staticmethod
    def _draw_brackets(
        surface: pygame.Surface,
        rect: pygame.Rect,
        color: tuple[int, int, int],
        width: int,
        arm: int,
    ) -> None:
        l, t, r, b = rect.left, rect.top, rect.right, rect.bottom
        pygame.draw.line(surface, color, (l, t), (l + arm, t), width)
        pygame.draw.line(surface, color, (l, t), (l, t + arm), width)
        pygame.draw.line(surface, color, (r, t), (r - arm, t), width)
        pygame.draw.line(surface, color, (r, t), (r, t + arm), width)
        pygame.draw.line(surface, color, (l, b), (l + arm, b), width)
        pygame.draw.line(surface, color, (l, b), (l, b - arm), width)
        pygame.draw.line(surface, color, (r, b), (r - arm, b), width)
        pygame.draw.line(surface, color, (r, b), (r, b - arm), width)

    def _draw_center_panel(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        difficulty: BotDifficulty,
        bot_thinking: bool,
        pulse: float,
    ) -> None:
        pygame.draw.rect(surface, Palette.CARD_BG, CENTER_CARD_RECT, border_radius=12)
        pygame.draw.rect(surface, Palette.CARD_BORDER, CENTER_CARD_RECT, width=1, border_radius=12)

        status_rect = pygame.Rect(CENTER_CARD_RECT.x + 16, CENTER_CARD_RECT.y + 16, 268, 76)
        status_title, status_sub, accent = self._status_content(engine, difficulty, bot_thinking)
        pygame.draw.rect(surface, Palette.CARD_INNER, status_rect, border_radius=8)
        pygame.draw.rect(surface, accent, status_rect, width=1, border_radius=8)
        bar = pygame.Rect(status_rect.x, status_rect.y + 8, 4, status_rect.height - 16)
        pygame.draw.rect(surface, accent, bar, border_radius=2)

        title_surf = self.fonts.heading.render(status_title, True, accent)
        sub_surf = self.fonts.small.render(status_sub, True, Palette.TEXT_SECONDARY)
        surface.blit(title_surf, (status_rect.x + 16, status_rect.y + 15))
        surface.blit(sub_surf, (status_rect.x + 16, status_rect.y + 42))

        if bot_thinking:
            dots = int(pulse * 4) % 4
            dot_text = "." * dots
            dot_surf = self.fonts.mono_bold.render(dot_text, True, accent)
            surface.blit(dot_surf, (status_rect.right - 34, status_rect.y + 15))

        fleet_rect = pygame.Rect(CENTER_CARD_RECT.x + 16, CENTER_CARD_RECT.y + 106, 268, 136)
        pygame.draw.rect(surface, Palette.CARD_INNER, fleet_rect, border_radius=8)
        pygame.draw.rect(surface, Palette.CARD_BORDER, fleet_rect, width=1, border_radius=8)
        header = self.fonts.mono_small.render("FLEET INTEGRITY", True, Palette.TEXT_MUTED)
        surface.blit(header, (fleet_rect.x + 12, fleet_rect.y + 10))

        self._draw_fleet_monitor(
            surface,
            fleet_rect.x + 12,
            fleet_rect.y + 34,
            "YOURS",
            engine.board_for(PlayerId.PLAYER_ONE),
            Palette.ACCENT_CYAN,
        )
        self._draw_fleet_monitor(
            surface,
            fleet_rect.x + 12,
            fleet_rect.y + 84,
            "ENEMY",
            engine.board_for(PlayerId.PLAYER_TWO),
            Palette.ACCENT_AMBER,
        )

        log_rect = pygame.Rect(CENTER_CARD_RECT.x + 16, CENTER_CARD_RECT.y + 256, 268, 202)
        pygame.draw.rect(surface, Palette.CARD_INNER, log_rect, border_radius=8)
        pygame.draw.rect(surface, Palette.CARD_BORDER, log_rect, width=1, border_radius=8)
        log_title = self.fonts.mono_small.render("COMBAT LOG", True, Palette.TEXT_MUTED)
        surface.blit(log_title, (log_rect.x + 12, log_rect.y + 10))

        recent = engine.history[-7:]
        if not recent:
            empty_text = "Awaiting first salvo..." if engine.phase is GamePhase.PLAYING else "Deploy ships to begin"
            empty_surf = self.fonts.small.render(empty_text, True, Palette.TEXT_MUTED)
            surface.blit(empty_surf, empty_surf.get_rect(center=(log_rect.centerx, log_rect.centery + 8)))
        else:
            y = log_rect.y + 34
            for record in reversed(recent):
                self._draw_log_entry(surface, log_rect.x + 12, y, record)
                y += 23

    def _status_content(
        self,
        engine: GameEngine,
        difficulty: BotDifficulty,
        bot_thinking: bool,
    ) -> tuple[str, str, tuple[int, int, int]]:
        if engine.phase is GamePhase.SETUP:
            p1 = engine.board_for(PlayerId.PLAYER_ONE)
            if p1.is_fleet_complete:
                return ("READY TO LAUNCH", "Press Launch Battle to engage", Palette.ACCENT_GREEN)
            left = len(p1.fleet_spec) - len(p1.ships)
            return ("DEPLOY FLEET", f"Place {left} more ship(s)  |  R rotate", Palette.ACCENT_CYAN)
        if engine.phase is GamePhase.FINISHED:
            if engine.winner is PlayerId.PLAYER_ONE:
                shots = engine.board_for(PlayerId.PLAYER_TWO).fired_shots_count
                return ("VICTORY", f"Enemy sunk in {shots} shots", Palette.ACCENT_GREEN)
            shots = engine.board_for(PlayerId.PLAYER_ONE).fired_shots_count
            return ("DEFEAT", f"Your fleet fell in {shots} shots", Palette.ACCENT_RED)
        if bot_thinking or engine.current_turn is PlayerId.PLAYER_TWO:
            return ("ENEMY TURN", f"{DIFFICULTY_LABELS[difficulty]} AI targeting", Palette.ACCENT_AMBER)
        return ("YOUR TURN", "Click enemy waters to fire", Palette.ACCENT_CYAN)

    def _draw_fleet_monitor(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        label: str,
        board: Board,
        alive_color: tuple[int, int, int],
    ) -> None:
        label_surf = self.fonts.mono_small.render(label, True, Palette.TEXT_SECONDARY)
        surface.blit(label_surf, (x, y))

        remaining_counts: dict[int, int] = {}
        for ship in board.ships:
            if not ship.is_sunk:
                remaining_counts[ship.length] = remaining_counts.get(ship.length, 0) + 1

        total_counts: dict[int, int] = {}
        for length in board.fleet_spec:
            total_counts[length] = total_counts.get(length, 0) + 1

        if not board.ships:
            count_text = "0/10"
        else:
            count_text = f"{len(board.remaining_ships)}/{len(board.fleet_spec)}"
        count_surf = self.fonts.mono_small.render(count_text, True, alive_color if board.remaining_ships else Palette.TEXT_MUTED)
        surface.blit(count_surf, (x + 244 - count_surf.get_width(), y))

        px = x
        py = y + 18
        seg_w = 10
        seg_h = 8
        for length in (4, 3, 2, 1):
            total = total_counts.get(length, 0)
            alive = remaining_counts.get(length, 0)
            for idx in range(total):
                is_alive = idx < alive
                color = alive_color if is_alive else (64, 34, 40)
                border = alive_color if is_alive else (105, 46, 52)
                for seg in range(length):
                    seg_rect = pygame.Rect(px + seg * (seg_w + 1), py, seg_w, seg_h)
                    pygame.draw.rect(surface, color, seg_rect, border_radius=2)
                    if not is_alive:
                        pygame.draw.rect(surface, border, seg_rect, width=1, border_radius=2)
                px += length * (seg_w + 1) + 9
            if length == 3:
                px = x
                py += 14

    def _draw_log_entry(self, surface: pygame.Surface, x: int, y: int, record: ShotRecord) -> None:
        is_player = record.shooter is PlayerId.PLAYER_ONE
        who = "YOU" if is_player else "BOT"
        who_color = Palette.ACCENT_CYAN if is_player else Palette.ACCENT_AMBER

        if record.outcome is ShotOutcome.SUNK:
            tag = f"SUNK {record.sunk_ship.length}" if record.sunk_ship else "SUNK"
            tag_color = Palette.ACCENT_RED
        elif record.outcome is ShotOutcome.HIT:
            tag = "HIT"
            tag_color = (251, 146, 60)
        else:
            tag = "MISS"
            tag_color = Palette.TEXT_MUTED

        turn_surf = self.fonts.mono_small.render(f"#{record.turn:02d}", True, Palette.TEXT_MUTED)
        who_surf = self.fonts.mono_small.render(who, True, who_color)
        coord_surf = self.fonts.mono_small.render(record.coord.to_label(), True, Palette.TEXT_PRIMARY)
        tag_surf = self.fonts.mono_small.render(tag, True, tag_color)

        surface.blit(turn_surf, (x, y))
        surface.blit(who_surf, (x + 34, y))
        surface.blit(coord_surf, (x + 76, y))
        surface.blit(tag_surf, (x + 244 - tag_surf.get_width(), y))

    def _draw_bottom_bar(
        self,
        surface: pygame.Surface,
        engine: GameEngine,
        setup_buttons: list[Button],
        finish_buttons: list[Button],
        mouse_pos: tuple[int, int],
        pulse: float,
        placement_orientation: Orientation,
        muted: bool,
    ) -> None:
        pygame.draw.rect(surface, Palette.CARD_BG, BOTTOM_BAR_RECT, border_radius=12)
        pygame.draw.rect(surface, Palette.CARD_BORDER, BOTTOM_BAR_RECT, width=1, border_radius=12)

        if engine.phase is GamePhase.SETUP:
            orient_text = "HORIZONTAL" if placement_orientation is Orientation.HORIZONTAL else "VERTICAL"
            label = self.fonts.mono_small.render(
                f"DEPLOY SHIPS  //  ORIENTATION: {orient_text}  //  CLICK SHIP TO REMOVE",
                True,
                Palette.TEXT_MUTED,
            )
            surface.blit(label, (BOTTOM_BAR_RECT.x + 20, BOTTOM_BAR_RECT.y + 10))
            for button in setup_buttons:
                button.draw(surface, self.fonts.body_bold, self.fonts.mono_small, button.contains(mouse_pos), pulse)
            return

        p_shots, p_acc, b_shots, b_acc = self._battle_stats(engine)
        stats = [
            ("YOUR SHOTS", str(p_shots), Palette.ACCENT_CYAN),
            ("YOUR ACCURACY", f"{p_acc:.0f}%", Palette.ACCENT_CYAN),
            ("ENEMY SHOTS", str(b_shots), Palette.ACCENT_AMBER),
            ("ENEMY ACCURACY", f"{b_acc:.0f}%", Palette.ACCENT_AMBER),
        ]
        sx = BOTTOM_BAR_RECT.x + 20
        sy = BOTTOM_BAR_RECT.y + 18
        for title, value, color in stats:
            box = pygame.Rect(sx, sy, 162, 64)
            pygame.draw.rect(surface, Palette.CARD_INNER, box, border_radius=8)
            pygame.draw.rect(surface, Palette.CARD_BORDER, box, width=1, border_radius=8)
            t_surf = self.fonts.mono_small.render(title, True, Palette.TEXT_MUTED)
            v_surf = self.fonts.title.render(value, True, color)
            surface.blit(t_surf, (box.x + 14, box.y + 10))
            surface.blit(v_surf, (box.x + 14, box.y + 28))
            sx += 176

        if engine.phase is GamePhase.FINISHED:
            for button in finish_buttons:
                button.draw(surface, self.fonts.body_bold, self.fonts.mono_small, button.contains(mouse_pos), pulse)
        else:
            sound_state = "MUTED" if muted else "ON"
            hint = self.fonts.mono_small.render(
                f"LMB FIRE   |   N NEW GAME   |   M SOUND ({sound_state})   |   ESC QUIT",
                True,
                Palette.TEXT_MUTED,
            )
            surface.blit(
                hint,
                hint.get_rect(midright=(BOTTOM_BAR_RECT.right - 24, BOTTOM_BAR_RECT.centery)),
            )

    @staticmethod
    def _battle_stats(engine: GameEngine) -> tuple[int, float, int, float]:
        p_shots = 0
        p_hits = 0
        b_shots = 0
        b_hits = 0
        for record in engine.history:
            if record.shooter is PlayerId.PLAYER_ONE:
                p_shots += 1
                if record.outcome in (ShotOutcome.HIT, ShotOutcome.SUNK):
                    p_hits += 1
            else:
                b_shots += 1
                if record.outcome in (ShotOutcome.HIT, ShotOutcome.SUNK):
                    b_hits += 1
        p_acc = (p_hits / p_shots * 100.0) if p_shots else 0.0
        b_acc = (b_hits / b_shots * 100.0) if b_shots else 0.0
        return p_shots, p_acc, b_shots, b_acc
