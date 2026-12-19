from __future__ import annotations

from dataclasses import dataclass
import math
import random

import pygame


@dataclass(slots=True)
class Ripple:
    x: float
    y: float
    max_radius: float
    duration: float
    color: tuple[int, int, int]
    width: int = 2
    elapsed: float = 0.0


@dataclass(slots=True)
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    duration: float
    color: tuple[int, int, int]
    elapsed: float = 0.0


@dataclass(slots=True)
class FlashCell:
    rect: pygame.Rect
    color: tuple[int, int, int]
    duration: float
    elapsed: float = 0.0


class EffectManager:
    def __init__(self) -> None:
        self._rng = random.Random()
        self._ripples: list[Ripple] = []
        self._particles: list[Particle] = []
        self._flashes: list[FlashCell] = []
        self.shake_timer = 0.0
        self.shake_duration = 0.22
        self.shake_magnitude = 0.0
        self.radar_angle = 0.0
        self.pulse_time = 0.0

    def spawn_miss(self, center: tuple[int, int]) -> None:
        cx, cy = float(center[0]), float(center[1])
        self._ripples.append(Ripple(cx, cy, 20.0, 0.45, (148, 163, 184), width=2, elapsed=0.0))
        self._ripples.append(Ripple(cx, cy, 27.0, 0.62, (56, 189, 248), width=1, elapsed=-0.10))

    def spawn_hit(self, center: tuple[int, int], cell_rect: pygame.Rect) -> None:
        cx, cy = float(center[0]), float(center[1])
        self._flashes.append(FlashCell(cell_rect.copy(), (251, 146, 60), 0.30))
        self._ripples.append(Ripple(cx, cy, 28.0, 0.42, (249, 115, 22), width=3))
        colors = ((251, 146, 60), (254, 215, 170), (239, 68, 68), (245, 158, 11))
        for _ in range(14):
            angle = self._rng.uniform(0.0, math.tau)
            speed = self._rng.uniform(45.0, 140.0)
            self._particles.append(
                Particle(
                    x=cx,
                    y=cy,
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    radius=self._rng.uniform(2.0, 4.2),
                    duration=self._rng.uniform(0.28, 0.52),
                    color=self._rng.choice(colors),
                )
            )

    def spawn_sunk(self, centers: list[tuple[int, int]], cell_rects: list[pygame.Rect]) -> None:
        colors = ((239, 68, 68), (251, 146, 60), (254, 215, 170), (245, 158, 11))
        for rect in cell_rects:
            self._flashes.append(FlashCell(rect.copy(), (239, 68, 68), 0.45))
        for idx, center in enumerate(centers):
            cx, cy = float(center[0]), float(center[1])
            self._ripples.append(
                Ripple(cx, cy, 42.0, 0.65, (239, 68, 68), width=3, elapsed=-idx * 0.04)
            )
        if centers:
            for i in range(22):
                cx, cy = centers[i % len(centers)]
                angle = self._rng.uniform(0.0, math.tau)
                speed = self._rng.uniform(55.0, 175.0)
                self._particles.append(
                    Particle(
                        x=float(cx),
                        y=float(cy),
                        vx=math.cos(angle) * speed,
                        vy=math.sin(angle) * speed,
                        radius=self._rng.uniform(2.5, 5.2),
                        duration=self._rng.uniform(0.38, 0.70),
                        color=self._rng.choice(colors),
                    )
                )
        self.shake_duration = 0.22
        self.shake_timer = 0.22
        self.shake_magnitude = 4.0

    def update(self, dt: float) -> None:
        self.radar_angle = (self.radar_angle + dt * 1.45) % math.tau
        self.pulse_time += dt

        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        alive_flashes: list[FlashCell] = []
        for flash in self._flashes:
            flash.elapsed += dt
            if flash.elapsed < flash.duration:
                alive_flashes.append(flash)
        self._flashes = alive_flashes

        alive_ripples: list[Ripple] = []
        for ripple in self._ripples:
            ripple.elapsed += dt
            if ripple.elapsed < ripple.duration:
                alive_ripples.append(ripple)
        self._ripples = alive_ripples

        damping = math.exp(-3.4 * dt)
        alive_particles: list[Particle] = []
        for p in self._particles:
            p.elapsed += dt
            if p.elapsed < p.duration:
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.vx *= damping
                p.vy *= damping
                alive_particles.append(p)
        self._particles = alive_particles

    def shake_offset(self) -> tuple[int, int]:
        if self.shake_timer <= 0.0 or self.shake_duration <= 0.0:
            return (0, 0)
        strength = self.shake_magnitude * (self.shake_timer / self.shake_duration)
        return (
            round(self._rng.uniform(-strength, strength)),
            round(self._rng.uniform(-strength, strength)),
        )

    def draw(self, surface: pygame.Surface) -> None:
        for flash in self._flashes:
            if flash.elapsed < 0.0:
                continue
            alpha = int(170 * (1.0 - flash.elapsed / flash.duration))
            if alpha <= 0:
                continue
            overlay = pygame.Surface(flash.rect.size, pygame.SRCALPHA)
            pygame.draw.rect(overlay, (*flash.color, alpha), overlay.get_rect(), border_radius=6)
            surface.blit(overlay, flash.rect.topleft)

        for ripple in self._ripples:
            if ripple.elapsed < 0.0:
                continue
            progress = ripple.elapsed / ripple.duration
            radius = max(2, int(ripple.max_radius * (progress ** 0.72)))
            alpha = int(210 * (1.0 - progress))
            if alpha <= 0:
                continue
            diameter = radius * 2 + 6
            overlay = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
            pygame.draw.circle(
                overlay,
                (*ripple.color, alpha),
                (diameter // 2, diameter // 2),
                radius,
                width=max(1, ripple.width),
            )
            surface.blit(overlay, (int(ripple.x) - diameter // 2, int(ripple.y) - diameter // 2))

        for p in self._particles:
            if p.elapsed < 0.0:
                continue
            progress = p.elapsed / p.duration
            alpha = int(245 * (1.0 - progress))
            radius = max(1, int(p.radius * (1.0 - 0.55 * progress)))
            if alpha <= 0:
                continue
            diameter = radius * 2 + 2
            overlay = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
            pygame.draw.circle(overlay, (*p.color, alpha), (radius + 1, radius + 1), radius)
            surface.blit(overlay, (int(p.x) - radius - 1, int(p.y) - radius - 1))

    def clear(self) -> None:
        self._ripples.clear()
        self._particles.clear()
        self._flashes.clear()
        self.shake_timer = 0.0
