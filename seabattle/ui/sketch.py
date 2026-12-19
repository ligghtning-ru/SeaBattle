from __future__ import annotations

import math
import random

import pygame

from seabattle.ai import Heatmap, normalize_heatmap
from seabattle.core import Board, CellState, Coord, Ship

from .theme import (
    BASE_HEIGHT,
    BASE_WIDTH,
    CELL_SIZE,
    ENEMY_GRID_RECT,
    LEFT_MARGIN_X,
    NOTEBOOK_STEP,
    PLAYER_GRID_RECT,
    RIGHT_MARGIN_X,
    SPINE_X,
    SPREAD_RECT,
    Direction,
    Palette,
)


def _wobbly_points(
    start: tuple[float, float],
    end: tuple[float, float],
    rng: random.Random,
    wobble: float,
    step: float = 18.0,
) -> list[tuple[float, float]]:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length = math.hypot(dx, dy)
    if length < 1.0:
        return [start, end]
    nx, ny = -dy / length, dx / length
    segments = max(2, int(length / step))
    points: list[tuple[float, float]] = []
    for i in range(segments + 1):
        t = i / segments
        fade = 0.35 if (i == 0 or i == segments) else 1.0
        offset = rng.uniform(-wobble, wobble) * fade
        points.append((start[0] + dx * t + nx * offset, start[1] + dy * t + ny * offset))
    return points


def sketch_line(
    surface: pygame.Surface,
    start: tuple[float, float],
    end: tuple[float, float],
    color: tuple[int, int, int],
    width: int = 2,
    seed: int = 0,
    wobble: float = 1.0,
    passes: int = 2,
) -> None:
    for p in range(passes):
        rng = random.Random(seed * 31 + p * 997)
        pts = _wobbly_points(start, end, rng, wobble=wobble * (1.0 if p == 0 else 1.25))
        pygame.draw.lines(surface, color, False, pts, width=max(1, width if p == 0 else width - 1))


def sketch_rect(
    surface: pygame.Surface,
    rect: pygame.Rect,
    color: tuple[int, int, int],
    width: int = 2,
    seed: int = 0,
    overshoot: int = 2,
) -> None:
    l, t, r, b = float(rect.left), float(rect.top), float(rect.right), float(rect.bottom)
    sketch_line(surface, (l - overshoot, t), (r + overshoot, t), color, width, seed + 1, wobble=0.9)
    sketch_line(surface, (r, t - overshoot), (r, b + overshoot), color, width, seed + 2, wobble=0.9)
    sketch_line(surface, (r + overshoot, b), (l - overshoot, b), color, width, seed + 3, wobble=0.9)
    sketch_line(surface, (l, b + overshoot), (l, t - overshoot), color, width, seed + 4, wobble=0.9)


def sketch_underline(
    surface: pygame.Surface,
    x1: float,
    x2: float,
    y: float,
    color: tuple[int, int, int],
    seed: int = 0,
    double: bool = False,
) -> None:
    sketch_line(surface, (x1, y), (x2, y - 0.5), color, width=2, seed=seed, wobble=1.1, passes=2)
    if double:
        sketch_line(surface, (x1 + 8, y + 5), (x2 - 12, y + 4.5), color, width=1, seed=seed + 17, wobble=1.0, passes=1)


def sketch_arrow(
    surface: pygame.Surface,
    center: tuple[int, int],
    direction: Direction,
    color: tuple[int, int, int],
    size: int = 9,
) -> None:
    cx, cy = center
    vectors = {
        Direction.RIGHT: (1, 0),
        Direction.DOWN: (0, 1),
        Direction.LEFT: (-1, 0),
        Direction.UP: (0, -1),
    }
    dx, dy = vectors[direction]
    px, py = -dy, dx
    tail = (cx - dx * size, cy - dy * size)
    tip = (cx + dx * size, cy + dy * size)
    left = (tip[0] - dx * (size * 0.65) + px * (size * 0.55), tip[1] - dy * (size * 0.65) + py * (size * 0.55))
    right = (tip[0] - dx * (size * 0.65) - px * (size * 0.55), tip[1] - dy * (size * 0.65) - py * (size * 0.55))
    pygame.draw.line(surface, color, tail, tip, 2)
    pygame.draw.line(surface, color, tip, left, 2)
    pygame.draw.line(surface, color, tip, right, 2)


def sketch_highlighter(
    surface: pygame.Surface,
    rect: pygame.Rect,
    color: tuple[int, int, int],
    alpha: int = 125,
    seed: int = 0,
) -> None:
    rng = random.Random(seed * 53 + 7)
    pad_l = rng.randint(1, 5)
    pad_r = rng.randint(1, 5)
    w = rect.width + pad_l + pad_r
    h = rect.height
    if w <= 2 or h <= 2:
        return
    overlay = pygame.Surface((w, h), pygame.SRCALPHA)
    skew = rng.randint(-3, 3)
    pts = [
        (max(0, skew), 2),
        (w - 2, rng.randint(0, 3)),
        (w - max(0, skew) - 1, h - 2),
        (rng.randint(0, 3), h - rng.randint(1, 4)),
    ]
    pygame.draw.polygon(overlay, (*color, alpha), pts)
    surface.blit(overlay, (rect.x - pad_l, rect.y))


def _ship_pixel_rect(grid_rect: pygame.Rect, ship: Ship, cell_size: int) -> pygame.Rect:
    pad = 5
    xs = [c.col for c in ship.cells]
    ys = [c.row for c in ship.cells]
    return pygame.Rect(
        grid_rect.x + min(xs) * cell_size + pad,
        grid_rect.y + min(ys) * cell_size + pad,
        (max(xs) - min(xs) + 1) * cell_size - pad * 2,
        (max(ys) - min(ys) + 1) * cell_size - pad * 2,
    )


def _draw_hatching(
    surface: pygame.Surface,
    rect: pygame.Rect,
    color: tuple[int, int, int],
    spacing: int = 9,
    width: int = 1,
) -> None:
    if rect.width <= 4 or rect.height <= 4:
        return
    span = rect.width + rect.height
    for offset in range(-rect.height, span, spacing):
        x1 = rect.left + offset
        y1 = rect.bottom
        x2 = x1 + rect.height
        y2 = rect.top
        if x1 < rect.left:
            y1 -= rect.left - x1
            x1 = rect.left
        if x2 > rect.right:
            y2 += x2 - rect.right
            x2 = rect.right
        if x1 <= x2 and y1 >= y2 and rect.left <= x1 <= rect.right and rect.left <= x2 <= rect.right:
            pygame.draw.line(surface, color, (x1, y1), (x2, y2), width)


def sketch_ship(
    surface: pygame.Surface,
    grid_rect: pygame.Rect,
    ship: Ship,
    cell_size: int = CELL_SIZE,
    sunk: bool = False,
    faded: bool = False,
) -> None:
    rect = _ship_pixel_rect(grid_rect, ship, cell_size)
    seed = ship.origin.row * 97 + ship.origin.col * 31 + ship.length * 13

    if faded:
        overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
        inner = overlay.get_rect()
        _draw_hatching(overlay, inner, (*Palette.PENCIL_LIGHT, 120), spacing=10, width=1)
        surface.blit(overlay, rect.topleft)
        sketch_rect(surface, rect, Palette.PENCIL_LIGHT, width=1, seed=seed, overshoot=1)
        return

    fill_alpha = 46 if not sunk else 38
    fill_color = Palette.INK_RED if sunk else Palette.HIGHLIGHT_BLUE
    overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(overlay, (*fill_color, fill_alpha), overlay.get_rect(), border_radius=4)
    hatch_color = (*Palette.INK_RED, 95) if sunk else (*Palette.INK_BLUE, 95)
    _draw_hatching(overlay, overlay.get_rect().inflate(-4, -4), hatch_color, spacing=9, width=1)
    surface.blit(overlay, rect.topleft)

    pen_color = Palette.INK_RED if sunk else Palette.INK_BLUE
    sketch_rect(surface, rect, pen_color, width=3 if not sunk else 2, seed=seed, overshoot=2)

    if len(ship.cells) > 1:
        for idx in range(1, len(ship.cells)):
            if ship.origin.row == ship.cells[idx].row:
                x = grid_rect.x + ship.cells[idx].col * cell_size
                sketch_line(surface, (x, rect.top + 3), (x, rect.bottom - 3), pen_color, 1, seed + idx * 7, 0.5, 1)
            else:
                y = grid_rect.y + ship.cells[idx].row * cell_size
                sketch_line(surface, (rect.left + 3, y), (rect.right - 3, y), pen_color, 1, seed + idx * 7, 0.5, 1)

    if sunk:
        sketch_rect(surface, rect.inflate(5, 5), Palette.INK_RED, width=2, seed=seed + 101, overshoot=3)


def sketch_ghost_ship(
    surface: pygame.Surface,
    grid_rect: pygame.Rect,
    ship: Ship,
    anchor_cell: tuple[int, int],
    direction: Direction,
    valid: bool,
    cell_size: int = CELL_SIZE,
) -> None:
    rect = _ship_pixel_rect(grid_rect, ship, cell_size)
    clipped = rect.clip(grid_rect)
    if clipped.width > 0 and clipped.height > 0:
        hl = Palette.HIGHLIGHT_GREEN if valid else Palette.HIGHLIGHT_RED
        pen = Palette.INK_GREEN if valid else Palette.INK_RED
        overlay = pygame.Surface(clipped.size, pygame.SRCALPHA)
        pygame.draw.rect(overlay, (*hl, 130), overlay.get_rect(), border_radius=4)
        surface.blit(overlay, clipped.topleft)
        sketch_rect(surface, clipped, pen, width=2, seed=409, overshoot=1)

    ar, ac = anchor_cell
    if 0 <= ar < 10 and 0 <= ac < 10:
        center = (
            grid_rect.x + ac * cell_size + cell_size // 2,
            grid_rect.y + ar * cell_size + cell_size // 2,
        )
        sketch_arrow(surface, center, direction, Palette.INK_GREEN if valid else Palette.INK_RED, size=10)


def sketch_miss(surface: pygame.Surface, cell_rect: pygame.Rect, seed: int = 0) -> None:
    rng = random.Random(seed * 73 + 11)
    cx = cell_rect.centerx + rng.randint(-2, 2)
    cy = cell_rect.centery + rng.randint(-2, 2)
    pygame.draw.circle(surface, Palette.INK_BLUE, (cx, cy), 4)
    pygame.draw.circle(surface, Palette.INK_DARK, (cx + 1, cy), 2)


def sketch_hit(
    surface: pygame.Surface,
    cell_rect: pygame.Rect,
    seed: int = 0,
    progress: float = 1.0,
) -> None:
    p = max(0.0, min(1.0, progress))
    pad = 10
    p1 = (cell_rect.left + pad, cell_rect.top + pad)
    p2 = (cell_rect.right - pad, cell_rect.bottom - pad)
    p3 = (cell_rect.right - pad, cell_rect.top + pad)
    p4 = (cell_rect.left + pad, cell_rect.bottom - pad)

    first_t = min(1.0, p * 2.0)
    if first_t > 0.0:
        end1 = (p1[0] + (p2[0] - p1[0]) * first_t, p1[1] + (p2[1] - p1[1]) * first_t)
        sketch_line(surface, p1, end1, Palette.INK_RED, width=4, seed=seed + 11, wobble=1.2, passes=2)

    second_t = max(0.0, min(1.0, (p - 0.5) * 2.0))
    if second_t > 0.0:
        end2 = (p3[0] + (p4[0] - p3[0]) * second_t, p3[1] + (p4[1] - p3[1]) * second_t)
        sketch_line(surface, p3, end2, Palette.INK_RED, width=4, seed=seed + 29, wobble=1.2, passes=2)


def sketch_mini_ship(
    surface: pygame.Surface,
    x: int,
    y: int,
    length: int,
    seg_size: int = 14,
    color: tuple[int, int, int] = Palette.INK_BLUE,
    crossed: bool = False,
    seed: int = 0,
) -> int:
    width = length * seg_size
    height = seg_size
    rect = pygame.Rect(x, y, width, height)
    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    tint = Palette.INK_RED if crossed else Palette.HIGHLIGHT_BLUE
    pygame.draw.rect(overlay, (*tint, 48), overlay.get_rect(), border_radius=2)
    _draw_hatching(overlay, overlay.get_rect().inflate(-2, -2), (*color, 95), spacing=6, width=1)
    surface.blit(overlay, rect.topleft)
    sketch_rect(surface, rect, color, width=2 if not crossed else 1, seed=seed, overshoot=1)
    for i in range(1, length):
        sx = x + i * seg_size
        pygame.draw.line(surface, color, (sx, y + 2), (sx, y + height - 2), 1)
    if crossed:
        sketch_line(surface, (x - 3, y + height // 2 + 1), (x + width + 3, y + height // 2 - 1), Palette.INK_RED, 2, seed + 5, 0.8, 2)
    return width


def sketch_title_doodle(surface: pygame.Surface, area: pygame.Rect) -> None:
    water_y = area.centery + 54
    for wave_idx in range(3):
        wy = water_y + wave_idx * 18
        pts: list[tuple[float, float]] = []
        for x in range(area.left + 20, area.right - 20, 12):
            y = wy + math.sin((x + wave_idx * 24) * 0.055) * 4.5
            pts.append((float(x), y))
        color = Palette.INK_BLUE if wave_idx == 0 else Palette.PAPER_GRID
        pygame.draw.lines(surface, color, False, pts, width=2 if wave_idx == 0 else 1)

    bx = area.centerx
    by = water_y - 4
    hull = [
        (bx - 120, by - 2),
        (bx + 112, by - 2),
        (bx + 144, by - 30),
        (bx + 70, by - 28),
        (bx - 96, by - 28),
        (bx - 132, by - 14),
    ]
    pygame.draw.polygon(surface, Palette.PAPER, hull)
    pygame.draw.polygon(surface, Palette.INK_BLUE, hull, width=3)

    deck = pygame.Rect(bx - 56, by - 64, 92, 36)
    pygame.draw.rect(surface, Palette.PAPER, deck)
    sketch_rect(surface, deck, Palette.INK_BLUE, width=2, seed=77, overshoot=1)
    bridge = pygame.Rect(bx - 30, by - 92, 44, 28)
    pygame.draw.rect(surface, Palette.PAPER, bridge)
    sketch_rect(surface, bridge, Palette.INK_BLUE, width=2, seed=81, overshoot=1)

    sketch_line(surface, (bx - 8, by - 92), (bx - 8, by - 138), Palette.INK_BLUE, 2, 83, 0.8, 1)
    sketch_line(surface, (bx - 22, by - 118), (bx + 6, by - 118), Palette.INK_BLUE, 2, 85, 0.6, 1)
    flag_pts = [(bx - 8, by - 138), (bx + 22, by - 130), (bx - 8, by - 122)]
    pygame.draw.polygon(surface, Palette.INK_RED, flag_pts)

    funnel = pygame.Rect(bx + 18, by - 88, 18, 24)
    pygame.draw.rect(surface, Palette.PAPER, funnel)
    sketch_rect(surface, funnel, Palette.INK_BLUE, width=2, seed=89, overshoot=1)
    for i, (px, py, r) in enumerate(((bx + 36, by - 102, 7), (bx + 52, by - 116, 10), (bx + 72, by - 126, 8))):
        pygame.draw.circle(surface, Palette.PENCIL_LIGHT, (px, py), r, width=1)

    turret_front = pygame.Rect(bx + 52, by - 46, 36, 18)
    pygame.draw.rect(surface, Palette.PAPER, turret_front)
    sketch_rect(surface, turret_front, Palette.INK_BLUE, width=2, seed=91, overshoot=1)
    sketch_line(surface, (bx + 88, by - 38), (bx + 128, by - 48), Palette.INK_BLUE, 3, 92, 0.5, 1)

    turret_back = pygame.Rect(bx - 102, by - 44, 34, 16)
    pygame.draw.rect(surface, Palette.PAPER, turret_back)
    sketch_rect(surface, turret_back, Palette.INK_BLUE, width=2, seed=93, overshoot=1)
    sketch_line(surface, (bx - 102, by - 37), (bx - 136, by - 45), Palette.INK_BLUE, 3, 94, 0.5, 1)

    for px in range(bx - 76, bx + 54, 24):
        pygame.draw.circle(surface, Palette.INK_BLUE, (px, by - 15), 3, width=1)

    arc_points: list[tuple[float, float]] = []
    for i in range(18):
        t = i / 17.0
        ax = bx + 130 - t * 230
        ay = by - 50 - math.sin(t * math.pi) * 118
        arc_points.append((ax, ay))
    for i in range(0, len(arc_points) - 1, 2):
        pygame.draw.line(surface, Palette.INK_RED, arc_points[i], arc_points[i + 1], 2)
    tx, ty = int(arc_points[-1][0]), int(arc_points[-1][1])
    sketch_hit(surface, pygame.Rect(tx - 18, ty - 18, 36, 36), seed=314, progress=1.0)

    for bx_bird, by_bird in ((area.left + 88, area.top + 48), (area.left + 126, area.top + 36), (area.right - 98, area.top + 54)):
        pygame.draw.arc(surface, Palette.PENCIL, pygame.Rect(bx_bird - 12, by_bird - 4, 12, 10), 0.2, 2.7, 1)
        pygame.draw.arc(surface, Palette.PENCIL, pygame.Rect(bx_bird, by_bird - 4, 12, 10), 0.4, 2.9, 1)


def _lerp_color(
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def draw_heatmap_overlay(
    surface: pygame.Surface,
    grid_rect: pygame.Rect,
    heatmap: Heatmap,
    board: Board,
    font: pygame.font.Font,
    reveal_ships: bool,
    cell_size: int = CELL_SIZE,
) -> None:
    total = sum(val for row in heatmap for val in row)
    if total <= 0.0:
        return

    norm = normalize_heatmap(heatmap)
    lemon = (254, 249, 195)
    amber = (253, 224, 71)
    orange = (251, 146, 60)
    coral = (239, 68, 68)

    for r in range(board.size):
        row_raw = heatmap[r]
        row_norm = norm[r]
        for c in range(board.size):
            raw = row_raw[c]
            if raw <= 0.0:
                continue
            coord = Coord(r, c)
            if board.cell_state(coord, reveal_ships=False) is not CellState.UNKNOWN:
                continue

            t = row_norm[c]
            if t < 0.35:
                color = lemon
                alpha = int(65 + 75 * (t / 0.35))
            elif t < 0.72:
                color = _lerp_color(amber, orange, (t - 0.35) / 0.37)
                alpha = int(130 + 35 * ((t - 0.35) / 0.37))
            else:
                color = _lerp_color(orange, coral, (t - 0.72) / 0.28)
                alpha = int(165 + 25 * ((t - 0.72) / 0.28))

            cell_rect = pygame.Rect(
                grid_rect.left + c * cell_size,
                grid_rect.top + r * cell_size,
                cell_size,
                cell_size,
            )
            fill_rect = cell_rect.inflate(-4, -4)
            overlay = pygame.Surface(fill_rect.size, pygame.SRCALPHA)
            pygame.draw.rect(overlay, (*color, alpha), overlay.get_rect(), border_radius=3)
            surface.blit(overlay, fill_rect.topleft)

            if t >= 0.999:
                arm = 8
                l, top, rt, b = fill_rect.left, fill_rect.top, fill_rect.right, fill_rect.bottom
                pygame.draw.line(surface, Palette.INK_RED, (l, top), (l + arm, top), 2)
                pygame.draw.line(surface, Palette.INK_RED, (l, top), (l, top + arm), 2)
                pygame.draw.line(surface, Palette.INK_RED, (rt, top), (rt - arm, top), 2)
                pygame.draw.line(surface, Palette.INK_RED, (rt, top), (rt, top + arm), 2)
                pygame.draw.line(surface, Palette.INK_RED, (l, b), (l + arm, b), 2)
                pygame.draw.line(surface, Palette.INK_RED, (l, b), (l, b - arm), 2)
                pygame.draw.line(surface, Palette.INK_RED, (rt, b), (rt - arm, b), 2)
                pygame.draw.line(surface, Palette.INK_RED, (rt, b), (rt, b - arm), 2)

            pct = (raw / total) * 100.0
            label = f"{pct:.0f}%" if pct >= 1.0 else "<1%"
            label_surf = font.render(label, True, Palette.INK_DARK)
            if reveal_ships and board.ship_at(coord) is not None:
                label_rect = label_surf.get_rect(bottomright=(cell_rect.right - 4, cell_rect.bottom - 3))
                backing = pygame.Surface((label_rect.width + 4, label_rect.height + 2), pygame.SRCALPHA)
                backing.fill((*Palette.CARD_PAPER, 195))
                surface.blit(backing, (label_rect.x - 2, label_rect.y - 1))
                surface.blit(label_surf, label_rect)
            else:
                surface.blit(label_surf, label_surf.get_rect(center=cell_rect.center))


def build_notebook_spread() -> pygame.Surface:
    surface = pygame.Surface((BASE_WIDTH, BASE_HEIGHT))
    surface.fill(Palette.DESK)
    pygame.draw.rect(surface, Palette.DESK_EDGE, surface.get_rect(), width=18)

    rng = random.Random(2026)
    for _ in range(280):
        x = rng.randrange(BASE_WIDTH)
        y = rng.randrange(BASE_HEIGHT)
        shade = rng.randint(36, 52)
        surface.set_at((x, y), (shade, shade - 5, shade - 9))

    for layer in range(5, 0, -1):
        shadow = pygame.Surface((SPREAD_RECT.width + layer * 4, SPREAD_RECT.height + layer * 4), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (12, 10, 8, 34), shadow.get_rect(), border_radius=8)
        surface.blit(shadow, (SPREAD_RECT.x - layer + 6, SPREAD_RECT.y - layer + 8))

    stack_rect = SPREAD_RECT.move(4, 4)
    pygame.draw.rect(surface, Palette.PAPER_SHADE, stack_rect, border_radius=5)
    pygame.draw.rect(surface, Palette.PAPER, SPREAD_RECT, border_radius=5)

    for _ in range(1200):
        x = rng.randrange(SPREAD_RECT.left, SPREAD_RECT.right)
        y = rng.randrange(SPREAD_RECT.top, SPREAD_RECT.bottom)
        delta = rng.randint(-6, 4)
        surface.set_at((x, y), (247 + delta, 243 + delta, 232 + delta))

    left_page = pygame.Rect(SPREAD_RECT.left, SPREAD_RECT.top, SPINE_X - SPREAD_RECT.left, SPREAD_RECT.height)
    right_page = pygame.Rect(SPINE_X, SPREAD_RECT.top, SPREAD_RECT.right - SPINE_X, SPREAD_RECT.height)

    x = PLAYER_GRID_RECT.left
    while x >= left_page.left:
        pygame.draw.line(surface, Palette.PAPER_GRID, (x, SPREAD_RECT.top), (x, SPREAD_RECT.bottom), 1)
        x -= NOTEBOOK_STEP
    x = PLAYER_GRID_RECT.left + NOTEBOOK_STEP
    while x <= left_page.right:
        pygame.draw.line(surface, Palette.PAPER_GRID, (x, SPREAD_RECT.top), (x, SPREAD_RECT.bottom), 1)
        x += NOTEBOOK_STEP

    x = ENEMY_GRID_RECT.left
    while x >= right_page.left:
        pygame.draw.line(surface, Palette.PAPER_GRID, (x, SPREAD_RECT.top), (x, SPREAD_RECT.bottom), 1)
        x -= NOTEBOOK_STEP
    x = ENEMY_GRID_RECT.left + NOTEBOOK_STEP
    while x <= right_page.right:
        pygame.draw.line(surface, Palette.PAPER_GRID, (x, SPREAD_RECT.top), (x, SPREAD_RECT.bottom), 1)
        x += NOTEBOOK_STEP

    y = PLAYER_GRID_RECT.top
    while y >= SPREAD_RECT.top:
        pygame.draw.line(surface, Palette.PAPER_GRID, (SPREAD_RECT.left, y), (SPREAD_RECT.right, y), 1)
        y -= NOTEBOOK_STEP
    y = PLAYER_GRID_RECT.top + NOTEBOOK_STEP
    while y <= SPREAD_RECT.bottom:
        pygame.draw.line(surface, Palette.PAPER_GRID, (SPREAD_RECT.left, y), (SPREAD_RECT.right, y), 1)
        y += NOTEBOOK_STEP

    pygame.draw.line(surface, Palette.PAPER_MARGIN, (LEFT_MARGIN_X, SPREAD_RECT.top), (LEFT_MARGIN_X, SPREAD_RECT.bottom), 2)
    pygame.draw.line(surface, Palette.PAPER_MARGIN, (RIGHT_MARGIN_X, SPREAD_RECT.top), (RIGHT_MARGIN_X, SPREAD_RECT.bottom), 2)

    crease = pygame.Surface((48, SPREAD_RECT.height), pygame.SRCALPHA)
    for dx in range(48):
        dist = abs(dx - 24) / 24.0
        alpha = int(52 * (1.0 - dist) ** 1.8)
        pygame.draw.line(crease, (80, 68, 56, alpha), (dx, 0), (dx, SPREAD_RECT.height))
    surface.blit(crease, (SPINE_X - 24, SPREAD_RECT.top))
    pygame.draw.line(surface, (150, 140, 126), (SPINE_X, SPREAD_RECT.top), (SPINE_X, SPREAD_RECT.bottom), 1)

    for i in range(14):
        ry = SPREAD_RECT.top + 42 + i * 56
        pygame.draw.circle(surface, (62, 54, 48), (SPINE_X - 18, ry), 5)
        pygame.draw.circle(surface, (62, 54, 48), (SPINE_X + 18, ry), 5)
        pygame.draw.arc(
            surface,
            Palette.SPINE_WIRE,
            pygame.Rect(SPINE_X - 20, ry - 9, 40, 18),
            0.0,
            math.pi,
            3,
        )
        pygame.draw.arc(
            surface,
            (132, 128, 122),
            pygame.Rect(SPINE_X - 18, ry - 8, 36, 14),
            0.3,
            math.pi - 0.3,
            1,
        )

    pygame.draw.rect(surface, (186, 178, 162), SPREAD_RECT, width=2, border_radius=5)
    return surface
