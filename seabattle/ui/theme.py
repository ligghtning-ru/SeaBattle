from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import pygame

from seabattle.core import Coord, Orientation

BASE_WIDTH = 1440
BASE_HEIGHT = 860
DEFAULT_WIDTH = 1200
DEFAULT_HEIGHT = 720
FPS = 60
NOTEBOOK_STEP = 24
CELL_SIZE = 48
GRID_PIXELS = CELL_SIZE * 10

SPREAD_RECT = pygame.Rect(40, 26, 1360, 808)
SPINE_X = 720
LEFT_MARGIN_X = 112
RIGHT_MARGIN_X = 1328
PLAYER_GRID_RECT = pygame.Rect(160, 146, GRID_PIXELS, GRID_PIXELS)
ENEMY_GRID_RECT = pygame.Rect(800, 146, GRID_PIXELS, GRID_PIXELS)


class Direction(str, Enum):
    RIGHT = "right"
    DOWN = "down"
    LEFT = "left"
    UP = "up"

    def clockwise(self) -> Direction:
        order = (Direction.RIGHT, Direction.DOWN, Direction.LEFT, Direction.UP)
        idx = order.index(self)
        return order[(idx + 1) % len(order)]

    def resolve_placement(self, anchor: Coord, length: int) -> tuple[Coord, Orientation]:
        if self is Direction.RIGHT:
            return anchor, Orientation.HORIZONTAL
        if self is Direction.DOWN:
            return anchor, Orientation.VERTICAL
        if self is Direction.LEFT:
            return Coord(anchor.row, anchor.col - length + 1), Orientation.HORIZONTAL
        return Coord(anchor.row - length + 1, anchor.col), Orientation.VERTICAL


class Palette:
    DESK = (44, 38, 34)
    DESK_EDGE = (28, 24, 21)
    PAPER = (247, 243, 232)
    PAPER_SHADE = (229, 222, 206)
    PAPER_GRID = (204, 221, 236)
    PAPER_MARGIN = (228, 162, 162)
    CARD_PAPER = (255, 253, 246)
    CARD_SHADOW = (182, 174, 158)
    CARD_DISABLED = (236, 232, 222)
    BOARD_TINT = (255, 254, 249)
    STICKY_YELLOW = (254, 240, 138)
    STICKY_GREEN = (187, 247, 208)
    STICKY_BLUE = (214, 232, 252)
    STICKY_RED = (254, 212, 212)
    SPINE_DARK = (56, 50, 45)
    SPINE_WIRE = (86, 82, 78)
    INK_BLUE = (22, 58, 142)
    INK_DARK = (15, 30, 66)
    INK_MUTED = (92, 110, 138)
    INK_RED = (196, 38, 38)
    INK_GREEN = (22, 128, 68)
    PENCIL = (72, 68, 62)
    PENCIL_LIGHT = (148, 142, 132)
    HIGHLIGHT_YELLOW = (253, 224, 71)
    HIGHLIGHT_BLUE = (186, 218, 250)
    HIGHLIGHT_GREEN = (164, 238, 198)
    HIGHLIGHT_RED = (254, 198, 198)


@dataclass(slots=True)
class Fonts:
    title: pygame.font.Font
    heading: pygame.font.Font
    body: pygame.font.Font
    body_bold: pygame.font.Font
    small: pygame.font.Font
    coord: pygame.font.Font
    tiny: pygame.font.Font


def load_fonts() -> Fonts:
    hand = "segoeprint,inkfree,bradleyhanditc,dejavusans"
    mono = "consolas,segoeui,arial,dejavusans"
    return Fonts(
        title=pygame.font.SysFont(hand, 46, bold=True),
        heading=pygame.font.SysFont(hand, 23, bold=True),
        body=pygame.font.SysFont(hand, 16),
        body_bold=pygame.font.SysFont(hand, 16, bold=True),
        small=pygame.font.SysFont(hand, 13),
        coord=pygame.font.SysFont(mono, 15, bold=True),
        tiny=pygame.font.SysFont(mono, 12),
    )
