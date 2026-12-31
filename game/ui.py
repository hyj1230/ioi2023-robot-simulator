"""Small, stateless drawing helpers and the two shared UI widgets."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

import pygame

from .assets import Assets
from .config import (
    BLUE,
    BLUE_HOVER,
    FONT_SIZE_BUTTON,
    FONT_SIZE_TAB,
    FONT_SIZE_TOAST,
    TAB_BAR_RECT,
    TOAST,
    TOAST_DURATION,
    WHITE,
    WINDOW_SIZE,
)


def draw_alpha_rect(
    surface: pygame.Surface,
    color: tuple[int, ...],
    rect: pygame.Rect,
    radius: int = 0,
) -> None:
    """Blit a translucent rounded rectangle without mutating ``surface``."""

    overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(overlay, color, overlay.get_rect(), border_radius=radius)
    surface.blit(overlay, rect.topleft)


def draw_pill_button(
    surface: pygame.Surface,
    assets: Assets,
    rect: pygame.Rect,
    label: str,
    hovered: bool,
    *,
    background: tuple[int, int, int] = BLUE,
    hover_background: tuple[int, int, int] = BLUE_HOVER,
    foreground: tuple[int, int, int] = WHITE,
    font_size: int = FONT_SIZE_BUTTON,
    disabled: bool = False,
) -> None:
    color = (150, 160, 175) if disabled else (hover_background if hovered else background)
    pygame.draw.rect(surface, color, rect, border_radius=3)
    text = assets.text(label, font_size, foreground)
    surface.blit(text, text.get_rect(center=rect.center))


def draw_tab(
    surface: pygame.Surface,
    assets: Assets,
    rect: pygame.Rect,
    label: str,
    selected: bool,
    hovered: bool,
) -> None:
    color = BLUE if selected or hovered else (64, 64, 64)
    text = assets.text(label, FONT_SIZE_TAB, color)
    surface.blit(text, text.get_rect(center=(rect.centerx, rect.centery - 1)))
    underline_color = BLUE if selected else WHITE
    underline = pygame.Rect(rect.x, rect.bottom - 2, rect.w, 2)
    pygame.draw.rect(surface, underline_color, underline)


def draw_tab_bar(surface: pygame.Surface, assets: Assets, rects, selected: int, mouse_pos) -> None:
    pygame.draw.rect(surface, WHITE, TAB_BAR_RECT, border_radius=4)
    labels = ("测试点信息", "详细信息")
    for index, (rect, label) in enumerate(zip(rects, labels)):
        draw_tab(surface, assets, rect, label, index == selected, rect.collidepoint(mouse_pos))


def draw_spinner(surface: pygame.Surface, assets: Assets, center: tuple[int, int], now: float) -> None:
    image = pygame.transform.rotate(assets.spinner, (now * 300) % 360)
    surface.blit(image, image.get_rect(center=center))


def draw_tooltip(
    surface: pygame.Surface,
    assets: Assets,
    text: str,
    *,
    center_x: Optional[int] = None,
    top: Optional[int] = None,
    bottom: Optional[int] = None,
    font_size: int = 14,
) -> None:
    """Draw a dark one-line tooltip, clamped to the window."""

    label = assets.text(text, font_size, WHITE)
    width = label.get_width() + 20
    height = label.get_height() + 10
    rect = pygame.Rect(0, 0, width, height)
    if center_x is not None:
        rect.centerx = center_x
    rect.x = max(4, min(rect.x, WINDOW_SIZE[0] - width - 4))
    if top is not None:
        rect.top = top
    elif bottom is not None:
        rect.bottom = bottom
    else:
        rect.top = 0
    draw_alpha_rect(surface, (51, 51, 51, 225), rect, radius=3)
    surface.blit(label, label.get_rect(center=rect.center))


@dataclass
class Toast:
    assets: Assets
    message: str = ""
    expires_at: float = 0.0

    def show(self, message: str, duration: float = TOAST_DURATION) -> None:
        self.message = message
        self.expires_at = time.monotonic() + duration

    @property
    def active(self) -> bool:
        return bool(self.message) and time.monotonic() < self.expires_at

    def draw(self, surface: pygame.Surface) -> None:
        if not self.active:
            return
        remaining = self.expires_at - time.monotonic()
        alpha = 255 if remaining > 0.35 else max(0, int(255 * remaining / 0.35))
        label = self.assets.text(self.message, FONT_SIZE_TOAST, WHITE).copy()
        width = min(max(label.get_width() + 32, 90), WINDOW_SIZE[0] - 24)
        rect = pygame.Rect(0, 0, width, 30)
        rect.center = (WINDOW_SIZE[0] // 2, WINDOW_SIZE[1] - 24)
        overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(overlay, (*TOAST[:3], min(TOAST[3], alpha)), overlay.get_rect(), border_radius=6)
        overlay.set_alpha(alpha)
        surface.blit(overlay, rect.topleft)
        label.set_alpha(alpha)
        surface.blit(label, label.get_rect(center=rect.center))


def contrasting_text_color(color: tuple[int, int, int]) -> tuple[int, int, int]:
    """Pick black or white text for a coloured cell."""

    luminance = (0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]) / 255
    return (20, 20, 20) if luminance > 0.55 else WHITE
