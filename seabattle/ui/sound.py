from __future__ import annotations

from array import array
import math
import random

import pygame

SAMPLE_RATE = 22050


def _clamp_i16(value: float) -> int:
    scaled = int(max(-1.0, min(1.0, value)) * 32767)
    return max(-32768, min(32767, scaled))


def _make_sound(samples: list[float]) -> pygame.mixer.Sound:
    pcm = array("h", (_clamp_i16(s) for s in samples))
    return pygame.mixer.Sound(buffer=pcm.tobytes())


def _build_click() -> list[float]:
    count = int(SAMPLE_RATE * 0.022)
    rng = random.Random(3)
    out: list[float] = []
    for i in range(count):
        frac = i / count
        env = math.sin(math.pi * frac)
        out.append(0.14 * env * (0.65 * math.sin(2.0 * math.pi * 820.0 * (i / SAMPLE_RATE)) + 0.35 * rng.uniform(-1.0, 1.0)))
    return out


def _build_place() -> list[float]:
    count = int(SAMPLE_RATE * 0.11)
    rng = random.Random(5)
    prev = 0.0
    out: list[float] = []
    for i in range(count):
        frac = i / count
        noise = rng.uniform(-1.0, 1.0)
        prev = prev * 0.65 + noise * 0.35
        env = math.sin(math.pi * frac) ** 0.8
        scratch = 0.18 * prev * (0.5 + 0.5 * math.sin(2.0 * math.pi * 18.0 * frac))
        out.append(env * scratch)
    return out


def _build_miss() -> list[float]:
    count = int(SAMPLE_RATE * 0.08)
    phase = 0.0
    out: list[float] = []
    for i in range(count):
        frac = i / count
        freq = 320.0 + (180.0 - 320.0) * frac
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = (1.0 - frac) ** 2.2
        out.append(0.20 * env * math.sin(phase))
    return out


def _build_hit() -> list[float]:
    count = int(SAMPLE_RATE * 0.19)
    rng = random.Random(13)
    phase = 0.0
    prev = 0.0
    out: list[float] = []
    for i in range(count):
        frac = i / count
        freq = 210.0 + (72.0 - 210.0) * (frac ** 0.65)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        noise = rng.uniform(-1.0, 1.0)
        prev = prev * 0.55 + noise * 0.45
        env = (1.0 - frac) ** 1.4
        out.append(env * (0.32 * math.sin(phase) + 0.22 * prev))
    return out


def _build_sunk() -> list[float]:
    count = int(SAMPLE_RATE * 0.36)
    rng = random.Random(29)
    phase = 0.0
    prev = 0.0
    out: list[float] = []
    for i in range(count):
        frac = i / count
        freq = 150.0 + (42.0 - 150.0) * (frac ** 0.6)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        noise = rng.uniform(-1.0, 1.0)
        prev = prev * 0.68 + noise * 0.32
        env = (1.0 - frac) ** 1.25
        out.append(env * (0.36 * math.sin(phase) + 0.28 * prev))
    return out


def _build_chime(notes: list[float], duration: float) -> list[float]:
    total = int(SAMPLE_RATE * duration)
    step = total // len(notes)
    out: list[float] = []
    for idx, freq in enumerate(notes):
        seg_len = step if idx < len(notes) - 1 else total - step * idx
        for i in range(seg_len):
            t = i / SAMPLE_RATE
            frac = i / max(1, seg_len)
            env = min(1.0, frac * 14.0) * ((1.0 - frac) ** 1.1)
            out.append(0.22 * env * math.sin(2.0 * math.pi * freq * t))
    return out


class SoundManager:
    def __init__(self) -> None:
        self.muted = False
        self._enabled = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
            self._sounds = {
                "click": _make_sound(_build_click()),
                "place": _make_sound(_build_place()),
                "miss": _make_sound(_build_miss()),
                "hit": _make_sound(_build_hit()),
                "sunk": _make_sound(_build_sunk()),
                "victory": _make_sound(_build_chime([523.25, 659.25, 783.99], 0.44)),
                "defeat": _make_sound(_build_chime([293.66, 220.0], 0.40)),
            }
            self._enabled = True
        except pygame.error:
            self._enabled = False
            self._sounds = {}

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted

    def play(self, name: str) -> None:
        if not self._enabled or self.muted:
            return
        sound = self._sounds.get(name)
        if sound is not None:
            try:
                sound.play()
            except pygame.error:
                pass
