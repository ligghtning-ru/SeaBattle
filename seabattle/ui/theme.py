from __future__ import annotations

from dataclasses import dataclass

import pygame

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 680
FPS = 60
CELL_SIZE = 40
GRID_PIXELS = CELL_SIZE * 10

HEADER_RECT = pygame.Rect(0, 0, WINDOW_WIDTH, 58)
PLAYER_CARD_RECT = pygame.Rect(24, 72, 450, 474)
PLAYER_GRID_RECT = pygame.Rect(60, 130, GRID_PIXELS, GRID_PIXELS)
CENTER_CARD_RECT = pygame.Rect(490, 72, 300, 474)
ENEMY_CARD_RECT = pygame.Rect(806, 72, 450, 474)
ENEMY_GRID_RECT = pygame.Rect(842, 130, GRID_PIXELS, GRID_PIXELS)
BOTTOM_BAR_RECT = pygame.Rect(24, 560, 1232, 100)


class Palette:
    BG = (9, 17, 30)
    BG_GRID = (14, 24, 42)
    HEADER_BG = (12, 22, 39)
    CARD_BG = (16, 27, 46)
    CARD_INNER = (12, 21, 36)
    CARD_BORDER = (30, 50, 80)
    WATER = (13, 31, 54)
    WATER_ALT = (15, 35, 60)
    GRID_LINE = (26, 52, 84)
    HOVER = (26, 62, 98)
    SHIP_FILL = (43, 108, 176)
    SHIP_HIGHLIGHT = (96, 165, 250)
    SHIP_BORDER = (147, 197, 253)
    SHIP_DECK = (28, 76, 128)
    GHOST_OK = (16, 185, 129)
    GHOST_BAD = (239, 68, 68)
    MISS_RING = (118, 138, 164)
    MISS_AUTO = (58, 76, 102)
    HIT_FILL = (234, 88, 12)
    HIT_CORE = (254, 215, 170)
    SUNK_FILL = (127, 29, 29)
    SUNK_BORDER = (239, 68, 68)
    TEXT_PRIMARY = (226, 232, 240)
    TEXT_SECONDARY = (148, 163, 184)
    TEXT_MUTED = (100, 116, 139)
    ACCENT_CYAN = (56, 189, 248)
    ACCENT_AMBER = (245, 158, 11)
    ACCENT_GREEN = (16, 185, 129)
    ACCENT_RED = (239, 68, 68)
    BTN_BG = (23, 38, 64)
    BTN_HOVER = (33, 55, 92)
    BTN_ACTIVE = (14, 116, 144)
    BTN_DISABLED = (18, 28, 46)
    BTN_BORDER = (46, 74, 112)


@dataclass(slots=True)
class Fonts:
    title: pygame.font.Font
    subtitle: pygame.font.Font
    heading: pygame.font.Font
    body: pygame.font.Font
    body_bold: pygame.font.Font
    small: pygame.font.Font
    mono: pygame.font.Font
    mono_small: pygame.font.Font
    mono_bold: pygame.font.Font


def load_fonts() -> Fonts:
    sans = "segoeui,arial,dejavusans"
    mono = "consolas,couriernew,dejavusansmono"
    return Fonts(
        title=pygame.font.SysFont(sans, 21, bold=True),
        subtitle=pygame.font.SysFont(mono, 11, bold=True),
        heading=pygame.font.SysFont(sans, 16, bold=True),
        body=pygame.font.SysFont(sans, 14),
        body_bold=pygame.font.SysFont(sans, 14, bold=True),
        small=pygame.font.SysFont(sans, 12),
        mono=pygame.font.SysFont(mono, 13, bold=True),
        mono_small=pygame.font.SysFont(mono, 11),
        mono_bold=pygame.font.SysFont(mono, 15, bold=True),
    )
