"""Modal rule editor: choose the five state colours, Z, and the action."""

from __future__ import annotations

from typing import Callable, Optional

import pygame

from .assets import Assets
from .config import (
    DANGER,
    EDITOR_ACTION_STEP,
    EDITOR_ACTION_TOP,
    EDITOR_BLUE,
    EDITOR_BLUE_HOVER,
    EDITOR_CLOSE_RECT,
    EDITOR_DELETE_RECT,
    EDITOR_DISPLAY_ORDER,
    EDITOR_PALETTE_ORIGIN,
    EDITOR_RECT,
    EDITOR_SAVE_RECT,
    EDITOR_STATE_RECTS,
    EDITOR_SWATCH_SIZE,
    FONT_SIZE_EDITOR_BODY,
    FONT_SIZE_EDITOR_SAVE,
    FONT_SIZE_EDITOR_TITLE,
    FOCUS,
    TEXT_MUTED,
    WHITE,
    WINDOW_SIZE,
)
from .engine import ACTIONS, ProgramError, Rule
from .ui import contrasting_text_color, draw_alpha_rect, draw_pill_button

ACTION_LABELS = {
    "H": "H: 停留",
    "W": "W: 移动到西邻（左边）",
    "S": "S: 移动到南邻（下方）",
    "E": "E: 移动到东邻（右边）",
    "N": "N: 移动到北邻（上方）",
    "T": "T: 终止程序",
}
NEGATIVE_ERROR = "当前格和颜色 Z 不能选择 -1 / -2"
POSITIVE_RANGE = range(-2, 20)


class RuleEditor:
    """A modal editor for one rule."""

    def __init__(
        self,
        assets: Assets,
        colors: dict[int, tuple[int, int, int]],
        rule: Optional[Rule],
        index: Optional[int],
        on_save: Callable[[Optional[int], Rule], Optional[str]],
        on_delete: Callable[[Optional[int]], None],
        on_close: Callable[[], None],
    ) -> None:
        self.assets = assets
        self.colors = colors
        self.index = index
        self.on_save = on_save
        self.on_delete = on_delete
        self.on_close = on_close
        self.cells = list(rule.cells) if rule is not None else [0, 0, 0, 0, 0]
        self.color = rule.color if rule is not None else 0
        self.action = rule.action if rule is not None else "T"
        self.focus = 0  # state component 0..4, or 5 for Z
        self.error: Optional[str] = None
        # The palette is labelled with numbers / 边界 / X to identify colours.
        # The five state tiles and Z use unlabelled colour blocks: selecting a
        # state is done by clicking the graphics themselves, not by editing a
        # textual state string.
        self.palette_swatches = {
            value: self._make_swatch(value, labelled=True) for value in POSITIVE_RANGE
        }
        self.state_swatches = {
            value: self._make_swatch(value, labelled=False) for value in POSITIVE_RANGE
        }
        self.z_text = assets.text("会把当前格子的颜色改为 Z：", FONT_SIZE_EDITOR_TITLE, TEXT_MUTED)
        # The Z colour row belongs below the whole cross.  It used to be
        # positioned from the top tile's bottom, which left it beside the
        # upper tiles and made it collide with the west tile once the longer
        # HarmonyOS label was used.
        self.z_rect = pygame.Rect(
            45 + self.z_text.get_width(),
            EDITOR_STATE_RECTS[4].bottom + 4,
            EDITOR_SWATCH_SIZE,
            EDITOR_SWATCH_SIZE,
        )

    def _make_swatch(self, value: int, labelled: bool) -> pygame.Surface:
        swatch = pygame.Surface((EDITOR_SWATCH_SIZE, EDITOR_SWATCH_SIZE)).convert()
        swatch.fill(self.colors[value])
        if labelled:
            if value == -1:
                pygame.draw.line(swatch, (255, 0, 0), (0, 0), (EDITOR_SWATCH_SIZE, EDITOR_SWATCH_SIZE), 2)
                pygame.draw.line(swatch, (255, 0, 0), (EDITOR_SWATCH_SIZE - 2, 0), (2, EDITOR_SWATCH_SIZE), 2)
            elif value == -2:
                label = self.assets.text("边界", 12, WHITE)
                swatch.blit(label, label.get_rect(center=swatch.get_rect().center))
            else:
                label = self.assets.text(str(value), 20, contrasting_text_color(self.colors[value]))
                swatch.blit(label, label.get_rect(center=swatch.get_rect().center))
        pygame.draw.rect(swatch, (0, 0, 0), swatch.get_rect(), width=1)
        return swatch

    def _allowed(self, value: int) -> bool:
        if value >= 0:
            return True
        # Boundary (-2) and blocked (-1) cells can only be neighbours; the
        # cell under the robot and the new colour Z must be real colours.
        return self.focus in (1, 2, 3, 4)

    def _set_error(self, message: Optional[str]) -> None:
        self.error = message

    def _save(self) -> None:
        try:
            rule = Rule(tuple(self.cells), self.color, self.action)
        except ProgramError as exc:
            self._set_error(str(exc))
            return
        error = self.on_save(self.index, rule)
        if error:
            self._set_error(error)
        else:
            self.on_close()

    def _delete(self) -> None:
        if self.index is not None:
            self.on_delete(self.index)
            self.on_close()
        else:
            self.on_close()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.on_close()
            return
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        pos = event.pos
        if EDITOR_CLOSE_RECT.collidepoint(pos):
            self.on_close()
            return
        if EDITOR_SAVE_RECT.collidepoint(pos):
            self._save()
            return
        if EDITOR_DELETE_RECT.collidepoint(pos):
            self._delete()
            return
        for display_index, rect in enumerate(EDITOR_STATE_RECTS):
            if rect.collidepoint(pos):
                self.focus = EDITOR_DISPLAY_ORDER[display_index]
                self._set_error(None)
                return
        if self.z_rect.collidepoint(pos):
            self.focus = 5
            self._set_error(None)
            return
        for index, value in enumerate(POSITIVE_RANGE):
            origin_x = EDITOR_PALETTE_ORIGIN[0] + (index % 11) * EDITOR_SWATCH_SIZE
            origin_y = EDITOR_PALETTE_ORIGIN[1] + (index // 11) * EDITOR_SWATCH_SIZE
            if pygame.Rect(origin_x, origin_y, EDITOR_SWATCH_SIZE, EDITOR_SWATCH_SIZE).collidepoint(pos):
                if not self._allowed(value):
                    self._set_error(NEGATIVE_ERROR)
                else:
                    self._set_error(None)
                    if self.focus == 5:
                        self.color = value
                    else:
                        self.cells[self.focus] = value
                return
        for index, action in enumerate(ACTIONS):
            rect = pygame.Rect(480, EDITOR_ACTION_TOP + index * EDITOR_ACTION_STEP, 195, 26)
            if rect.collidepoint(pos):
                self.action = action
                self._set_error(None)
                return

    def draw(self, surface: pygame.Surface) -> None:
        mouse_pos = pygame.mouse.get_pos()
        draw_alpha_rect(surface, (0, 0, 0, 115), pygame.Rect(0, 0, *WINDOW_SIZE))
        pygame.draw.rect(surface, WHITE, EDITOR_RECT, border_radius=4)

        title = self.assets.text("机器人识别到的状态组", FONT_SIZE_EDITOR_TITLE, TEXT_MUTED)
        surface.blit(title, (45, 95))
        surface.blit(self.assets.image("close"), EDITOR_CLOSE_RECT)

        for display_index, rect in enumerate(EDITOR_STATE_RECTS):
            state_index = EDITOR_DISPLAY_ORDER[display_index]
            surface.blit(self.state_swatches[self.cells[state_index]], rect)
            if self.focus == state_index:
                pygame.draw.rect(surface, FOCUS, rect, width=3)

        surface.blit(self.assets.text("然后执行指令：", FONT_SIZE_EDITOR_TITLE, TEXT_MUTED), (480, 172))
        for index, action in enumerate(ACTIONS):
            top = EDITOR_ACTION_TOP + index * EDITOR_ACTION_STEP
            label = self.assets.text(ACTION_LABELS[action], FONT_SIZE_EDITOR_BODY, TEXT_MUTED)
            surface.blit(label, (490, top + 3))
            if self.action == action:
                pygame.draw.rect(surface, FOCUS, (480, top, 195, 26), width=2)

        surface.blit(self.z_text, (45, self.z_rect.y + 12))
        surface.blit(self.state_swatches[self.color], self.z_rect)
        if self.focus == 5:
            pygame.draw.rect(surface, FOCUS, self.z_rect, width=3)
        y = EDITOR_PALETTE_ORIGIN[1]
        for index, value in enumerate(POSITIVE_RANGE):
            x = EDITOR_PALETTE_ORIGIN[0] + (index % 11) * EDITOR_SWATCH_SIZE
            y = EDITOR_PALETTE_ORIGIN[1] + (index // 11) * EDITOR_SWATCH_SIZE
            surface.blit(self.palette_swatches[value], (x, y))

        draw_pill_button(
            surface,
            self.assets,
            EDITOR_SAVE_RECT,
            "保存",
            EDITOR_SAVE_RECT.collidepoint(mouse_pos),
            background=EDITOR_BLUE,
            hover_background=EDITOR_BLUE_HOVER,
            font_size=FONT_SIZE_EDITOR_SAVE,
        )
        delete_enabled = self.index is not None
        draw_pill_button(
            surface,
            self.assets,
            EDITOR_DELETE_RECT,
            "删除",
            EDITOR_DELETE_RECT.collidepoint(mouse_pos),
            background=WHITE,
            hover_background=(240, 244, 255),
            foreground=EDITOR_BLUE if delete_enabled else (170, 178, 190),
            font_size=FONT_SIZE_EDITOR_SAVE,
            disabled=not delete_enabled,
        )
        if delete_enabled:
            border_color = EDITOR_BLUE
        else:
            border_color = (195, 201, 211)
        pygame.draw.rect(surface, border_color, EDITOR_DELETE_RECT, width=2, border_radius=3)

        if self.error:
            error = self.assets.text(self.error, FONT_SIZE_EDITOR_BODY, DANGER)
            surface.blit(error, (45, 377))
