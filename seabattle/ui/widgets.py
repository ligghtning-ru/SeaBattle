from __future__ import annotations

from dataclasses import dataclass
import math

import pygame

from .theme import Palette


@dataclass(slots=True)
class Button:
    rect: pygame.Rect
    label: str
    accent: tuple[int, int, int] | None = None
    active: bool = False
    disabled: bool = False
    badge: str = ""

    def contains(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        badge_font: pygame.font.Font,
        hovered: bool,
        pulse: float = 0.0,
    ) -> None:
        if self.disabled:
            bg = Palette.BTN_DISABLED
            border = Palette.CARD_BORDER
            text_color = Palette.TEXT_MUTED
        elif self.active:
            bg = Palette.BTN_ACTIVE
            border = Palette.ACCENT_CYAN
            text_color = Palette.TEXT_PRIMARY
        elif self.accent is not None:
            r, g, b = self.accent
            boost = 22 if hovered else int(10 * (0.5 + 0.5 * math.sin(pulse * 4.2)))
            bg = (min(255, r // 2 + boost), min(255, g // 2 + boost), min(255, b // 2 + boost))
            border = self.accent
            text_color = Palette.TEXT_PRIMARY
        elif hovered:
            bg = Palette.BTN_HOVER
            border = Palette.ACCENT_CYAN
            text_color = Palette.TEXT_PRIMARY
        else:
            bg = Palette.BTN_BG
            border = Palette.BTN_BORDER
            text_color = Palette.TEXT_PRIMARY

        pygame.draw.rect(surface, bg, self.rect, border_radius=8)
        pygame.draw.rect(surface, border, self.rect, width=1 if not self.active else 2, border_radius=8)

        label_surf = font.render(self.label, True, text_color)
        if self.badge:
            badge_surf = badge_font.render(self.badge, True, Palette.ACCENT_CYAN if not self.disabled else Palette.TEXT_MUTED)
            total_w = label_surf.get_width() + 8 + badge_surf.get_width()
            start_x = self.rect.centerx - total_w // 2
            surface.blit(label_surf, (start_x, self.rect.centery - label_surf.get_height() // 2))
            badge_rect = pygame.Rect(
                start_x + label_surf.get_width() + 6,
                self.rect.centery - badge_surf.get_height() // 2 - 2,
                badge_surf.get_width() + 8,
                badge_surf.get_height() + 4,
            )
            pygame.draw.rect(surface, Palette.CARD_INNER, badge_rect, border_radius=4)
            surface.blit(badge_surf, (badge_rect.x + 4, badge_rect.y + 2))
        else:
            surface.blit(label_surf, label_surf.get_rect(center=self.rect.center))
