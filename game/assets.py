"""Image, font, text and surface cache used by the UI."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

import pygame

from .config import HEADER_BOTTOM, HEADER_TOP, WINDOW_SIZE
from .resources import FONT_PATH, IMAGE_DIR


IMAGE_FILES = {
    "robot": "robot.png",
    "play": "icon_play.png",
    "pause": "icon_pause.png",
    "step": "icon_step.png",
    "reset": "icon_reset.png",
    "edit": "icon_edit.png",
    "close": "icon_close.png",
    "delete": "icon_delete.png",
    "add": "icon_add.png",
    "rule": "icon_rule.png",
}


class Assets:
    """Owns all pygame resources so widgets never touch paths directly."""

    def __init__(self, image_dir: Optional[Path] = None) -> None:
        self.image_dir = Path(image_dir or IMAGE_DIR)
        self.font_path: Optional[Path] = FONT_PATH if FONT_PATH.exists() else None
        self.images: dict[str, pygame.Surface] = {}
        for key, filename in IMAGE_FILES.items():
            path = self.image_dir / filename
            if not path.exists():
                raise FileNotFoundError(f"缺少图片素材：{path}")
            self.images[key] = pygame.image.load(str(path)).convert_alpha()
        self.spinner = self._build_spinner()
        self._header: Optional[pygame.Surface] = None

    @staticmethod
    def _build_spinner() -> pygame.Surface:
        """The original open ring, cached once."""

        surface = pygame.Surface((32 * 4, 32 * 4), pygame.SRCALPHA)
        pygame.draw.circle(
            surface,
            (255, 255, 255),
            (32 * 2, 32 * 2),
            32 * 2,
            width=8,
            draw_top_right=True,
            draw_top_left=True,
            draw_bottom_left=True,
            draw_bottom_right=False,
        )
        return pygame.transform.smoothscale(surface, (32, 32)).convert_alpha()

    @lru_cache(maxsize=32)
    def font(self, size: int) -> pygame.font.Font:
        """HarmonyOS Sans SC when bundled, otherwise a Chinese-capable fallback."""

        if self.font_path is not None:
            return pygame.font.Font(str(self.font_path), size)
        return pygame.font.SysFont(
            "HarmonyOS Sans SC, Microsoft YaHei, PingFang SC, Noto Sans CJK SC, SimHei",
            size,
        )

    @lru_cache(maxsize=512)
    def text(self, value: str, size: int, color: tuple[int, int, int]) -> pygame.Surface:
        return self.font(size).render(value, True, color)

    def image(self, key: str) -> pygame.Surface:
        return self.images[key]

    @lru_cache(maxsize=64)
    def scaled(self, key: str, width: int, height: int) -> pygame.Surface:
        return pygame.transform.smoothscale(self.image(key), (width, height))

    @property
    def header_surface(self) -> pygame.Surface:
        if self._header is None:
            surface = pygame.Surface((WINDOW_SIZE[0], 50)).convert()
            width, height = surface.get_size()
            for x in range(width):
                t = x / max(width - 1, 1)
                color = tuple(
                    round(HEADER_TOP[i] + (HEADER_BOTTOM[i] - HEADER_TOP[i]) * t)
                    for i in range(3)
                )
                pygame.draw.line(surface, color, (x, 0), (x, height))
            self._header = surface
        return self._header
