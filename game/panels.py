"""The three main panels: test cases, maze details and the command list."""

from __future__ import annotations

import math
import time
from typing import TYPE_CHECKING, Optional

import pygame

from .config import (
    AC_GREEN,
    ADD_ICON_RECT,
    CARD_BLUE,
    CARD_BLUE_HOVER,
    CARD_COLUMNS,
    CARD_GAP,
    CARD_SCROLL_STEP,
    CARD_SIZE,
    CARD_TOP_PADDING,
    COMMAND_HEADER,
    COMMAND_HEADER_RECT,
    COMMAND_LIST_RECT,
    COMMAND_PANEL_RECT,
    COMMAND_ROW_HEIGHT,
    COMMAND_SCROLL_STEP,
    CONTENT_RECT,
    DETAIL_BUTTON_RECTS,
    DETAIL_SIMULATION_INTERVAL,
    FONT_SIZE_CARD_NUMBER,
    FONT_SIZE_CARD_STATUS,
    FONT_SIZE_COMMAND_HEADER,
    FONT_SIZE_COMMAND_ROW,
    FONT_SIZE_EDITOR_BODY,
    FONT_SIZE_TOOLTIP,
    PC_AMBER,
    SCROLLBAR,
    SCROLLBAR_HIT_WIDTH,
    SCROLLBAR_HOVER,
    SCROLLBAR_WIDTH,
    TEXT_MUTED,
    WA_RED,
    WHITE,
    WINDOW_SIZE,
)
from .engine import (
    AC,
    FINISHED,
    PARTIAL,
    Simulation,
)
from .ui import (
    contrasting_text_color,
    draw_spinner,
    draw_tooltip,
)

if TYPE_CHECKING:
    from .app import App


class TestCasesPanel:
    """The 4-column scrollable grid of 20 test cards."""

    def __init__(self, app: "App") -> None:
        self.app = app
        self.scroll_y = 0

    @property
    def max_scroll(self) -> int:
        rows = math.ceil(len(self.app.mazes) / CARD_COLUMNS)
        total_height = CARD_TOP_PADDING + rows * CARD_SIZE + max(0, rows - 1) * CARD_GAP
        return max(0, total_height - CONTENT_RECT.height)

    def reset(self) -> None:
        self.scroll_y = 0

    def _clamp(self) -> None:
        self.scroll_y = max(0, min(self.scroll_y, self.max_scroll))

    def _card_at(self, pos: tuple[int, int]) -> Optional[tuple[int, pygame.Rect]]:
        if not CONTENT_RECT.collidepoint(pos):
            return None
        local_x = pos[0] - (CONTENT_RECT.x + 20)
        local_y = pos[1] - (CONTENT_RECT.y + CARD_TOP_PADDING) + self.scroll_y
        if local_x < 0 or local_y < 0:
            return None
        column = local_x // (CARD_SIZE + CARD_GAP)
        row = local_y // (CARD_SIZE + CARD_GAP)
        if column >= CARD_COLUMNS:
            return None
        within_x = local_x % (CARD_SIZE + CARD_GAP)
        within_y = local_y % (CARD_SIZE + CARD_GAP)
        if within_x >= CARD_SIZE or within_y >= CARD_SIZE:
            return None
        index = row * CARD_COLUMNS + column
        if index >= len(self.app.mazes):
            return None
        rect = pygame.Rect(
            CONTENT_RECT.x + 20 + column * (CARD_SIZE + CARD_GAP),
            CONTENT_RECT.y + CARD_TOP_PADDING + row * (CARD_SIZE + CARD_GAP) - self.scroll_y,
            CARD_SIZE,
            CARD_SIZE,
        )
        return index, rect

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEWHEEL:
            if CONTENT_RECT.collidepoint(pygame.mouse.get_pos()):
                self.scroll_y -= event.y * CARD_SCROLL_STEP
                self._clamp()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            hit = self._card_at(event.pos)
            if hit is not None:
                index, _ = hit
                self.app.open_test(index)

    def _card_color(self, result: Optional[str]) -> tuple[int, int, int]:
        if result == AC:
            return AC_GREEN
        if result == PARTIAL:
            return PC_AMBER
        if result is None:
            return CARD_BLUE
        return WA_RED

    def _status_label(self, result: str) -> Optional[str]:
        if result == AC:
            return "AC"
        if result == PARTIAL:
            return "PC"
        return "WA"

    def draw(self, surface: pygame.Surface) -> None:
        mouse_pos = pygame.mouse.get_pos()
        self._clamp()
        previous_clip = surface.get_clip()
        surface.set_clip(CONTENT_RECT)
        now = time.monotonic()
        hovered_card: Optional[tuple[int, pygame.Rect]] = None

        for index, maze in enumerate(self.app.mazes):
            column = index % CARD_COLUMNS
            row = index // CARD_COLUMNS
            x = CONTENT_RECT.x + 20 + column * (CARD_SIZE + CARD_GAP)
            y = CONTENT_RECT.y + CARD_TOP_PADDING + row * (CARD_SIZE + CARD_GAP) - self.scroll_y
            card = pygame.Rect(x, y, CARD_SIZE, CARD_SIZE)
            if card.bottom < CONTENT_RECT.top or card.top > CONTENT_RECT.bottom:
                continue
            is_hovered = card.collidepoint(mouse_pos) and CONTENT_RECT.collidepoint(mouse_pos)
            if is_hovered:
                hovered_card = (index, card)
            result = self.app.results[index]
            card_color = self._card_color(result)
            if is_hovered and result is None:
                card_color = CARD_BLUE_HOVER
            pygame.draw.rect(surface, card_color, card)

            number = self.app.assets.text(f"#{index + 1}", FONT_SIZE_CARD_NUMBER, WHITE)
            surface.blit(number, (x + 6, y + 5 + (18 - number.get_height()) // 2))

            if result is None:
                draw_spinner(surface, self.app.assets, card.center, now)
            else:
                label = self._status_label(result)
                status = self.app.assets.text(label or "", FONT_SIZE_CARD_STATUS, WHITE)
                surface.blit(status, status.get_rect(center=card.center))

        surface.set_clip(previous_clip)

        if hovered_card is not None:
            index, card = hovered_card
            error = self.app.errors[index]
            if error and self.app.results[index] not in (None, AC):
                if card.centery < WINDOW_SIZE[1] // 2:
                    draw_tooltip(
                        surface,
                        self.app.assets,
                        error,
                        center_x=card.centerx,
                        top=card.bottom + 6,
                        font_size=FONT_SIZE_TOOLTIP,
                    )
                else:
                    draw_tooltip(
                        surface,
                        self.app.assets,
                        error,
                        center_x=card.centerx,
                        bottom=card.top - 6,
                        font_size=FONT_SIZE_TOOLTIP,
                    )


class DetailPanel:
    """One test's maze with reset/step/play controls."""

    def __init__(self, app: "App", test_index: int = 0) -> None:
        self.app = app
        self.test_index = test_index
        self.simulation: Optional[Simulation] = None
        self.playing = False
        self.accumulator = 0.0
        self._robot_cache: dict[int, pygame.Surface] = {}

    def reset(self) -> None:
        maze = self.app.mazes[self.test_index]
        self.simulation = Simulation(maze, self.app.program.snapshot())
        self.playing = False
        self.accumulator = 0.0

    def set_test(self, index: int) -> None:
        self.test_index = index
        self.reset()

    def _finish_message(self, result: Optional[str]) -> None:
        if result and result not in (FINISHED,):
            self.app.toast.show(f"模拟结束：{result}")

    def advance_once(self) -> None:
        if self.simulation is None or self.simulation.finished:
            self.playing = False
            return
        result = self.simulation.advance()
        if result is not None:
            self.playing = False
            self._finish_message(result)

    def update(self, dt: float) -> None:
        if self.simulation is None or not self.playing:
            return
        self.accumulator += dt
        advanced = 0
        while (
            self.accumulator >= DETAIL_SIMULATION_INTERVAL
            and self.simulation is not None
            and not self.simulation.finished
            and advanced < 200
        ):
            self.accumulator -= DETAIL_SIMULATION_INTERVAL
            self.advance_once()
            advanced += 1
        if self.simulation is not None and self.simulation.finished:
            self.playing = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        pos = event.pos
        if DETAIL_BUTTON_RECTS[0].collidepoint(pos):
            self.reset()
        elif DETAIL_BUTTON_RECTS[1].collidepoint(pos):
            if not self.playing:
                self.advance_once()
        elif DETAIL_BUTTON_RECTS[2].collidepoint(pos):
            if self.simulation is None or self.simulation.finished:
                return
            self.playing = not self.playing
            self.accumulator = 0.0
            if not self.playing:
                self.accumulator = 0.0

    def _robot(self, size: int) -> pygame.Surface:
        if size not in self._robot_cache:
            self._robot_cache[size] = self.app.assets.scaled("robot", size, size)
        return self._robot_cache[size]

    def draw(self, surface: pygame.Surface) -> None:
        if self.simulation is None:
            self.reset()
        assert self.simulation is not None
        maze = self.simulation.maze
        cell_size = max(1, min(CONTENT_RECT.w, CONTENT_RECT.h) // max(maze.width, maze.height))
        map_width = cell_size * maze.width
        map_height = cell_size * maze.height
        origin_x = CONTENT_RECT.x + (CONTENT_RECT.w - map_width) // 2
        origin_y = CONTENT_RECT.y + (CONTENT_RECT.h - map_height) // 2

        previous_clip = surface.get_clip()
        surface.set_clip(CONTENT_RECT)
        number_font_size = min(28, max(8, cell_size // 2))
        grid = self.simulation.grid
        for row in range(1, maze.height + 1):
            for column in range(1, maze.width + 1):
                x = origin_x + (column - 1) * cell_size
                y = origin_y + (row - 1) * cell_size
                rect = pygame.Rect(x, y, cell_size, cell_size)
                value = grid[row][column]
                background = self.app.colors.get(value, (255, 0, 255))
                pygame.draw.rect(surface, background, rect)
                if value == -1:
                    pygame.draw.line(surface, (255, 0, 0), rect.topleft, rect.bottomright, max(1, cell_size // 40))
                    pygame.draw.line(surface, (255, 0, 0), (rect.right - 1, rect.top), (rect.left + 1, rect.bottom - 1), max(1, cell_size // 40))
                else:
                    if value == -2:
                        label = self.app.assets.text("边界", max(8, number_font_size - 4), contrasting_text_color(background))
                    else:
                        label = self.app.assets.text(str(value), number_font_size, contrasting_text_color(background))
                    surface.blit(label, label.get_rect(center=rect.center))
                pygame.draw.rect(surface, (0, 0, 0), rect, width=1)

        robot_size = max(1, int(cell_size / 1.3))
        robot = self._robot(robot_size)
        robot_center = (
            origin_x + (self.simulation.y - 1) * cell_size + cell_size // 2,
            origin_y + (self.simulation.x - 1) * cell_size + cell_size // 2,
        )
        robot_rect = pygame.Rect(0, 0, robot_size, robot_size)
        robot_rect.center = robot_center
        surface.blit(robot, robot_rect)
        surface.set_clip(previous_clip)

        mouse_pos = pygame.mouse.get_pos()
        icons = ("reset", "step", "pause" if self.playing else "play")
        labels = ("重置", "单步执行", "暂停" if self.playing else "播放")
        hovered = None
        for index, rect in enumerate(DETAIL_BUTTON_RECTS):
            is_hovered = rect.collidepoint(mouse_pos) and CONTENT_RECT.collidepoint(mouse_pos)
            if is_hovered:
                hovered = index
                pygame.draw.rect(surface, (235, 243, 250), rect.inflate(8, 8), border_radius=4)
            surface.blit(self.app.assets.image(icons[index]), rect)
        if hovered is not None:
            rect = DETAIL_BUTTON_RECTS[hovered]
            draw_tooltip(
                surface,
                self.app.assets,
                labels[hovered],
                center_x=rect.centerx,
                bottom=rect.top - 6,
                font_size=FONT_SIZE_TOOLTIP,
            )


class CommandPanel:
    """The right-hand scrolling list of rules."""

    def __init__(self, app: "App") -> None:
        self.app = app
        self.scroll_y = 0
        self.dragging = False
        self.drag_offset = 0

    @property
    def max_scroll(self) -> int:
        return max(0, len(self.app.program) * COMMAND_ROW_HEIGHT - COMMAND_LIST_RECT.height)

    def reset(self) -> None:
        self.scroll_y = 0
        self.dragging = False

    def scroll_to_end(self) -> None:
        self.scroll_y = self.max_scroll

    def _clamp(self) -> None:
        self.scroll_y = max(0, min(self.scroll_y, self.max_scroll))

    def _thumb_rect(self) -> Optional[pygame.Rect]:
        content_height = len(self.app.program) * COMMAND_ROW_HEIGHT
        if content_height <= COMMAND_LIST_RECT.height:
            return None
        viewport = COMMAND_LIST_RECT.height
        thumb_height = max(30, int(round(viewport * viewport / content_height)))
        track_height = viewport - thumb_height
        thumb_y = COMMAND_LIST_RECT.top + int(track_height * (self.scroll_y / self.max_scroll)) if self.max_scroll else COMMAND_LIST_RECT.top
        x = COMMAND_PANEL_RECT.right - SCROLLBAR_WIDTH
        return pygame.Rect(x, thumb_y, SCROLLBAR_WIDTH, thumb_height)

    def _row_at(self, pos: tuple[int, int]) -> Optional[int]:
        if not COMMAND_LIST_RECT.collidepoint(pos):
            return None
        local_y = pos[1] - COMMAND_LIST_RECT.top + self.scroll_y
        row = local_y // COMMAND_ROW_HEIGHT
        if 0 <= row < len(self.app.program):
            return row
        return None

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEWHEEL:
            if COMMAND_PANEL_RECT.collidepoint(pygame.mouse.get_pos()):
                self.scroll_y -= event.y * COMMAND_SCROLL_STEP
                self._clamp()
            return
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 4:
                if COMMAND_PANEL_RECT.collidepoint(event.pos):
                    self.scroll_y -= COMMAND_SCROLL_STEP
                    self._clamp()
                return
            if event.button == 5:
                if COMMAND_PANEL_RECT.collidepoint(event.pos):
                    self.scroll_y += COMMAND_SCROLL_STEP
                    self._clamp()
                return
            if event.button != 1:
                return
            if ADD_ICON_RECT.collidepoint(event.pos):
                self.app.open_new_rule()
                return
            thumb = self._thumb_rect()
            if thumb is not None:
                hit_rect = thumb.inflate(SCROLLBAR_HIT_WIDTH - SCROLLBAR_WIDTH, 0)
                if hit_rect.collidepoint(event.pos):
                    self.dragging = True
                    self.drag_offset = event.pos[1] - thumb.top
                    return
            row = self._row_at(event.pos)
            if row is not None:
                row_top = COMMAND_LIST_RECT.top + row * COMMAND_ROW_HEIGHT - self.scroll_y
                edit_rect = pygame.Rect(665, row_top + 11, 16, 16)
                if edit_rect.collidepoint(event.pos):
                    self.app.open_edit_rule(row)
            return
        if event.type == pygame.MOUSEMOTION and self.dragging:
            thumb = self._thumb_rect()
            if thumb is None:
                self.dragging = False
                return
            track_height = COMMAND_LIST_RECT.height - thumb.height
            if track_height <= 0:
                return
            top = event.pos[1] - self.drag_offset
            top = max(COMMAND_LIST_RECT.top, min(COMMAND_LIST_RECT.top + track_height, top))
            fraction = (top - COMMAND_LIST_RECT.top) / track_height
            self.scroll_y = int(round(fraction * self.max_scroll))
            return
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False

    @staticmethod
    def _format_rule(rule) -> str:
        cells = ",".join(str(value) for value in rule.cells)
        return f"S:[{cells}] Z:{rule.color} A:{rule.action}"

    def draw(self, surface: pygame.Surface) -> None:
        self._clamp()
        mouse_pos = pygame.mouse.get_pos()
        pygame.draw.rect(surface, WHITE, COMMAND_PANEL_RECT, border_radius=4)
        pygame.draw.rect(
            surface,
            COMMAND_HEADER,
            COMMAND_HEADER_RECT,
            border_top_left_radius=4,
            border_top_right_radius=4,
        )
        title = self.app.assets.text("指令区", FONT_SIZE_COMMAND_HEADER, TEXT_MUTED)
        surface.blit(title, (480, 72))
        count = self.app.assets.text(f"{len(self.app.program)} 条", FONT_SIZE_COMMAND_ROW, (80, 80, 80))
        count_rect = count.get_rect(right=643, centery=title.get_rect(topleft=(480, 72)).centery)
        surface.blit(count, count_rect)
        surface.blit(self.app.assets.image("add"), ADD_ICON_RECT)

        previous_clip = surface.get_clip()
        surface.set_clip(COMMAND_LIST_RECT)
        if not self.app.program:
            empty = self.app.assets.text("还没有指令，点击 + 添加", FONT_SIZE_EDITOR_BODY, (130, 136, 145))
            surface.blit(empty, empty.get_rect(center=COMMAND_LIST_RECT.center))
        else:
            first = max(0, self.scroll_y // COMMAND_ROW_HEIGHT)
            last = min(len(self.app.program), first + COMMAND_LIST_RECT.height // COMMAND_ROW_HEIGHT + 2)
            for index in range(first, last):
                rule = self.app.program.rules[index]
                row_top = COMMAND_LIST_RECT.top + index * COMMAND_ROW_HEIGHT - self.scroll_y
                row_rect = pygame.Rect(COMMAND_LIST_RECT.x, row_top, COMMAND_LIST_RECT.w, COMMAND_ROW_HEIGHT)
                if row_rect.bottom < COMMAND_LIST_RECT.top or row_rect.top > COMMAND_LIST_RECT.bottom:
                    continue
                if row_rect.collidepoint(mouse_pos) and not self.dragging:
                    pygame.draw.rect(surface, (244, 249, 255), row_rect)
                surface.blit(self.app.assets.scaled("rule", 16, 17), (480, row_top + 10))
                label = self.app.assets.text(self._format_rule(rule), FONT_SIZE_COMMAND_ROW, TEXT_MUTED)
                surface.blit(label, label.get_rect(midleft=(500, row_top + 19)))
                surface.blit(self.app.assets.scaled("edit", 16, 16), (665, row_top + 11))
        surface.set_clip(previous_clip)

        thumb = self._thumb_rect()
        if thumb is not None:
            color = SCROLLBAR_HOVER if thumb.collidepoint(mouse_pos) or self.dragging else SCROLLBAR
            pygame.draw.rect(surface, color, thumb, border_radius=2)

        if ADD_ICON_RECT.collidepoint(mouse_pos):
            draw_tooltip(
                surface,
                self.app.assets,
                "添加指令",
                center_x=ADD_ICON_RECT.centerx,
                top=ADD_ICON_RECT.bottom + 6,
                font_size=FONT_SIZE_TOOLTIP,
            )
