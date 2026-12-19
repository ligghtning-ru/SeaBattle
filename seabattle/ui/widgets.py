from __future__ import annotations

from dataclasses import dataclass

import pygame

from .sketch import sketch_arrow, sketch_highlighter, sketch_mini_ship, sketch_rect
from .theme import Direction, Palette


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
            pen = Palette.PENCIL_LIGHT
            text_color = Palette.PENCIL_LIGHT
        else:
            pen = Palette.INK_BLUE
            text_color = Palette.INK_DARK

        if not self.disabled:
            if self.active:
                sketch_highlighter(surface, self.rect.inflate(-4, -4), self.highlight or Palette.HIGHLIGHT_YELLOW, alpha=145, seed=self.seed)
            elif self.highlight is not None:
                alpha = 165 if hovered else 108
                sketch_highlighter(surface, self.rect.inflate(-4, -4), self.highlight, alpha=alpha, seed=self.seed)
            elif hovered:
                sketch_highlighter(surface, self.rect.inflate(-4, -4), Palette.HIGHLIGHT_BLUE, alpha=110, seed=self.seed)

        border_width = 3 if (self.active and not self.disabled) else 2
        sketch_rect(surface, self.rect, pen, width=border_width, seed=self.seed, overshoot=1)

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
            surface.blit(title_surf, (self.rect.x + 18, self.rect.y + 8))
            surface.blit(sub_surf, (self.rect.x + 18, self.rect.y + 34))
            return

        label_surf = font.render(self.label, True, text_color)
        surface.blit(label_surf, label_surf.get_rect(center=self.rect.center))
