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
    count = int(SAMPLE_RATE * 0.025)
    out: list[float] = []
    for i in range(count):
        t = i / SAMPLE_RATE
        env = math.sin(math.pi * i / count)
        out.append(0.18 * env * math.sin(2.0 * math.pi * 680.0 * t))
    return out


def _build_place() -> list[float]:
    count = int(SAMPLE_RATE * 0.12)
    phase = 0.0
    out: list[float] = []
    for i in range(count):
        frac = i / count
        freq = 820.0 + (1040.0 - 820.0) * frac
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = math.sin(math.pi * min(1.0, frac * 6.0) * 0.5) * (1.0 - frac) ** 1.6
        out.append(0.22 * env * math.sin(phase))
    return out


def _build_miss() -> list[float]:
    count = int(SAMPLE_RATE * 0.18)
    rng = random.Random(7)
    phase = 0.0
    prev = 0.0
    out: list[float] = []
    for i in range(count):
        frac = i / count
        freq = 260.0 + (110.0 - 260.0) * frac
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        noise = rng.uniform(-1.0, 1.0)
        prev = prev * 0.8 + noise * 0.2
        env = (1.0 - frac) ** 1.8
        tone = 0.22 * math.sin(phase)
        splash = 0.16 * prev * math.sin(math.pi * frac)
        out.append(env * (tone + splash))
    return out


def _build_hit() -> list[float]:
    count = int(SAMPLE_RATE * 0.22)
    rng = random.Random(13)
    phase = 0.0
    prev = 0.0
    out: list[float] = []
    for i in range(count):
        frac = i / count
        freq = 150.0 + (48.0 - 150.0) * (frac ** 0.7)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        noise = rng.uniform(-1.0, 1.0)
        prev = prev * 0.55 + noise * 0.45
        env = (1.0 - frac) ** 1.5
        out.append(env * (0.42 * math.sin(phase) + 0.24 * prev))
    return out


def _build_sunk() -> list[float]:
    count = int(SAMPLE_RATE * 0.42)
    rng = random.Random(29)
    phase = 0.0
    prev = 0.0
    out: list[float] = []
    for i in range(count):
        frac = i / count
        freq = 110.0 + (30.0 - 110.0) * (frac ** 0.6)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        noise = rng.uniform(-1.0, 1.0)
        prev = prev * 0.72 + noise * 0.28
        env = (1.0 - frac) ** 1.35
        boom = 0.45 * math.sin(phase) + 0.30 * prev
        out.append(env * boom)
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
            env = min(1.0, frac * 12.0) * ((1.0 - frac) ** 1.15)
            out.append(0.24 * env * (math.sin(2.0 * math.pi * freq * t) + 0.2 * math.sin(4.0 * math.pi * freq * t)))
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
                "victory": _make_sound(_build_chime([523.25, 659.25, 783.99], 0.45)),
                "defeat": _make_sound(_build_chime([293.66, 220.0], 0.42)),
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
