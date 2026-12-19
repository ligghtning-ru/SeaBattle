from __future__ import annotations

from dataclasses import dataclass

import pygame

from .sketch import sketch_arrow, sketch_mini_ship, sketch_rect
from .theme import Direction, Palette


def _brighten(color: tuple[int, int, int], amount: int) -> tuple[int, int, int]:
    return (
        min(255, color[0] + amount),
        min(255, color[1] + amount),
        min(255, color[2] + amount),
    )


@dataclass(slots=True)
class InkButton:
    rect: pygame.Rect
    label: str
    highlight: tuple[int, int, int] | None = None
    active: bool = False
    disabled: bool = False
    sublabel: str = ""
    badge: str = ""
    seed: int = 1
    ship_length: int | None = None
    direction_icon: Direction | None = None

    def contains(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        small_font: pygame.font.Font,
        hovered: bool,
    ) -> None:
        if self.disabled:
            shadow_rect = self.rect.move(2, 2)
            pygame.draw.rect(surface, Palette.PAPER_SHADE, shadow_rect, border_radius=3)
            pygame.draw.rect(surface, Palette.CARD_DISABLED, self.rect, border_radius=3)
            pen = Palette.PENCIL_LIGHT
            text_color = Palette.PENCIL_LIGHT
            sketch_rect(surface, self.rect, pen, width=2, seed=self.seed, overshoot=1)
        else:
            offset = 2 if hovered else 4
            shadow_rect = self.rect.move(offset, offset)
            pygame.draw.rect(surface, Palette.CARD_SHADOW, shadow_rect, border_radius=3)

            if self.active:
                fill = self.highlight or Palette.STICKY_YELLOW
            elif self.highlight is not None:
                fill = _brighten(self.highlight, 18) if hovered else self.highlight
            elif hovered:
                fill = Palette.STICKY_BLUE
            else:
                fill = Palette.CARD_PAPER

            pygame.draw.rect(surface, fill, self.rect, border_radius=3)
            if self.sublabel:
                bar_color = Palette.INK_BLUE if self.active else Palette.PAPER_GRID
                bar_rect = pygame.Rect(self.rect.x + 2, self.rect.y + 2, 7, self.rect.height - 4)
                pygame.draw.rect(surface, bar_color, bar_rect, border_radius=1)

            strong = self.active or self.highlight is not None
            pen = Palette.INK_DARK if strong else Palette.INK_BLUE
            text_color = Palette.INK_DARK
            sketch_rect(surface, self.rect, pen, width=3 if strong else 2, seed=self.seed, overshoot=1)

        if self.ship_length is not None:
            seg = 14
            ship_w = self.ship_length * seg
            sx = self.rect.x + (self.rect.width - ship_w) // 2
            sy = self.rect.y + 10
            sketch_mini_ship(
                surface,
                sx,
                sy,
                self.ship_length,
                seg_size=seg,
                color=pen,
                crossed=self.disabled,
                seed=self.seed + self.ship_length,
            )
            if self.badge:
                badge_surf = small_font.render(self.badge, True, text_color)
                surface.blit(badge_surf, badge_surf.get_rect(center=(self.rect.centerx, self.rect.bottom - 14)))
            return

        if self.direction_icon is not None:
            label_surf = font.render(self.label, True, text_color)
            total_w = label_surf.get_width() + 26
            start_x = self.rect.centerx - total_w // 2
            surface.blit(label_surf, (start_x, self.rect.centery - label_surf.get_height() // 2))
            sketch_arrow(
                surface,
                (start_x + label_surf.get_width() + 16, self.rect.centery + 1),
                self.direction_icon,
                pen,
                size=8,
            )
            return

        if self.sublabel:
            title_surf = font.render(self.label, True, text_color)
            sub_surf = small_font.render(self.sublabel, True, Palette.PENCIL if not self.disabled else Palette.PENCIL_LIGHT)
            surface.blit(title_surf, (self.rect.x + 22, self.rect.y + 8))
            surface.blit(sub_surf, (self.rect.x + 22, self.rect.y + 34))
            return

        label_surf = font.render(self.label, True, text_color)
        surface.blit(label_surf, label_surf.get_rect(center=self.rect.center))
