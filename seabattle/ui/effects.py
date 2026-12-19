from __future__ import annotations

from dataclasses import dataclass
import math
import random

import pygame

from .theme import Palette


@dataclass(slots=True)
class InkRing:
    x: float
    y: float
    max_radius: float
    duration: float
    color: tuple[int, int, int]
    elapsed: float = 0.0


@dataclass(slots=True)
class InkFleck:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    duration: float
    color: tuple[int, int, int]
    elapsed: float = 0.0


@dataclass(slots=True)
class HitStroke:
    key: tuple[int, int, int, int]
    duration: float = 0.18
    elapsed: float = 0.0


class EffectManager:
    def __init__(self) -> None:
        self._rng = random.Random()
        self._rings: list[InkRing] = []
        self._flecks: list[InkFleck] = []
        self._strokes: dict[tuple[int, int, int, int], HitStroke] = {}
        self.shake_timer = 0.0
        self.shake_duration = 0.16
        self.shake_magnitude = 0.0
        self.pulse_time = 0.0

    @staticmethod
    def _rect_key(rect: pygame.Rect) -> tuple[int, int, int, int]:
        return (rect.x, rect.y, rect.width, rect.height)

    def spawn_miss(self, center: tuple[int, int]) -> None:
        self._rings.append(InkRing(float(center[0]), float(center[1]), 18.0, 0.34, Palette.INK_BLUE))

    def spawn_hit(self, center: tuple[int, int], cell_rect: pygame.Rect) -> None:
        key = self._rect_key(cell_rect)
        self._strokes[key] = HitStroke(key=key, duration=0.18, elapsed=0.0)
        self._rings.append(InkRing(float(center[0]), float(center[1]), 26.0, 0.32, Palette.INK_RED))
        for _ in range(8):
            angle = self._rng.uniform(0.0, math.tau)
            speed = self._rng.uniform(35.0, 95.0)
            self._flecks.append(
                InkFleck(
                    x=float(center[0]),
                    y=float(center[1]),
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    radius=self._rng.uniform(1.5, 3.0),
                    duration=self._rng.uniform(0.24, 0.42),
                    color=Palette.INK_RED,
                )
            )

    def spawn_sunk(self, centers: list[tuple[int, int]], cell_rects: list[pygame.Rect]) -> None:
        for rect in cell_rects:
            key = self._rect_key(rect)
            self._strokes[key] = HitStroke(key=key, duration=0.18, elapsed=0.0)
        for idx, center in enumerate(centers):
            self._rings.append(
                InkRing(float(center[0]), float(center[1]), 34.0, 0.46, Palette.INK_RED, elapsed=-idx * 0.04)
            )
            for _ in range(5):
                angle = self._rng.uniform(0.0, math.tau)
                speed = self._rng.uniform(45.0, 125.0)
                self._flecks.append(
                    InkFleck(
                        x=float(center[0]),
                        y=float(center[1]),
                        vx=math.cos(angle) * speed,
                        vy=math.sin(angle) * speed,
                        radius=self._rng.uniform(1.8, 3.4),
                        duration=self._rng.uniform(0.30, 0.52),
                        color=Palette.INK_RED,
                    )
                )
        self.shake_duration = 0.16
        self.shake_timer = 0.16
        self.shake_magnitude = 3.0

    def hit_progress(self, cell_rect: pygame.Rect) -> float:
        stroke = self._strokes.get(self._rect_key(cell_rect))
        if stroke is None or stroke.duration <= 0.0:
            return 1.0
        return max(0.0, min(1.0, stroke.elapsed / stroke.duration))

    def update(self, dt: float) -> None:
        self.pulse_time += dt
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        for key in list(self._strokes):
            stroke = self._strokes[key]
            stroke.elapsed += dt
            if stroke.elapsed >= stroke.duration:
                del self._strokes[key]

        alive_rings: list[InkRing] = []
        for ring in self._rings:
            ring.elapsed += dt
            if ring.elapsed < ring.duration:
                alive_rings.append(ring)
        self._rings = alive_rings

        damping = math.exp(-4.0 * dt)
        alive_flecks: list[InkFleck] = []
        for fleck in self._flecks:
            fleck.elapsed += dt
            if fleck.elapsed < fleck.duration:
                fleck.x += fleck.vx * dt
                fleck.y += fleck.vy * dt
                fleck.vx *= damping
                fleck.vy *= damping
                alive_flecks.append(fleck)
        self._flecks = alive_flecks

    def shake_offset(self) -> tuple[int, int]:
        if self.shake_timer <= 0.0 or self.shake_duration <= 0.0:
            return (0, 0)
        strength = self.shake_magnitude * (self.shake_timer / self.shake_duration)
        return (
            round(self._rng.uniform(-strength, strength)),
            round(self._rng.uniform(-strength, strength)),
        )

    def draw(self, surface: pygame.Surface) -> None:
        for ring in self._rings:
            if ring.elapsed < 0.0:
                continue
            progress = ring.elapsed / ring.duration
            radius = max(2, int(ring.max_radius * (progress ** 0.7)))
            alpha = int(165 * (1.0 - progress))
            if alpha <= 0:
                continue
            diameter = radius * 2 + 4
            overlay = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
            pygame.draw.circle(overlay, (*ring.color, alpha), (diameter // 2, diameter // 2), radius, width=2)
            surface.blit(overlay, (int(ring.x) - diameter // 2, int(ring.y) - diameter // 2))

        for fleck in self._flecks:
            if fleck.elapsed < 0.0:
                continue
            progress = fleck.elapsed / fleck.duration
            alpha = int(200 * (1.0 - progress))
            radius = max(1, int(fleck.radius * (1.0 - 0.5 * progress)))
            if alpha <= 0:
                continue
            diameter = radius * 2 + 2
            overlay = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
            pygame.draw.circle(overlay, (*fleck.color, alpha), (radius + 1, radius + 1), radius)
            surface.blit(overlay, (int(fleck.x) - radius - 1, int(fleck.y) - radius - 1))

    def clear(self) -> None:
        self._rings.clear()
        self._flecks.clear()
        self._strokes.clear()
        self.shake_timer = 0.0
