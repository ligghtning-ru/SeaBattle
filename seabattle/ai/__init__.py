from __future__ import annotations

import random

from .base import BotDifficulty, BotStrategy, Heatmap, normalize_heatmap
from .classic_v1 import ClassicV1Bot
from .easy import EasyBot
from .hard import HardBot
from .medium import MediumBot
from .placement import place_fleet_tactically


def create_bot(difficulty: BotDifficulty, rng: random.Random | None = None) -> BotStrategy:
    factories: dict[BotDifficulty, type[BotStrategy]] = {
        BotDifficulty.EASY: EasyBot,
        BotDifficulty.CLASSIC_V1: ClassicV1Bot,
        BotDifficulty.MEDIUM: MediumBot,
        BotDifficulty.HARD: HardBot,
    }
    return factories[difficulty](rng=rng)


__all__ = [
    "BotDifficulty",
    "BotStrategy",
    "ClassicV1Bot",
    "EasyBot",
    "HardBot",
    "Heatmap",
    "MediumBot",
    "create_bot",
    "normalize_heatmap",
    "place_fleet_tactically",
]
