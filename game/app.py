"""Application loop and state for the IOI2023 robot contest simulator."""

from __future__ import annotations

import queue
import threading
from collections import Counter
from typing import Optional

import pygame

from .assets import Assets
from .config import (
    ANSWER_RECT,
    APP_TITLE,
    CAPTION_INTERVAL,
    CONTENT_RECT,
    FONT_SIZE_TITLE,
    HEADER_RECT,
    SUBMIT_RECT,
    TAB_RECTS,
    TARGET_FPS,
    WHITE,
    WINDOW_BG,
    WINDOW_SIZE,
)
from .editor import RuleEditor
from .engine import AC, PARTIAL, Program, ProgramError, Simulation
from .panels import CommandPanel, DetailPanel, TestCasesPanel
from .resources import (
    load_colors,
    load_mazes,
    load_reference_program,
    load_sample_program,
)
from .ui import Toast, draw_pill_button, draw_tab_bar


class App:
    def __init__(self) -> None:
        # Only the subsystems this app actually uses.  Avoiding pygame.init()
        # also avoids touching an audio device that the simulator never needs.
        pygame.display.init()
        pygame.font.init()
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        self.clock = pygame.time.Clock()
        self.assets = Assets()
        pygame.display.set_icon(self.assets.image("robot"))
        pygame.display.set_caption(APP_TITLE)

        self.mazes = load_mazes()
        self.colors = load_colors()
        self.program = self._startup_program()
        self.results: list[Optional[str]] = [None] * len(self.mazes)
        self.errors: list[Optional[str]] = [None] * len(self.mazes)

        self.active_tab = 0
        self.tests_panel = TestCasesPanel(self)
        self.detail_panel = DetailPanel(self, 0)
        self.command_panel = CommandPanel(self)
        self.editor: Optional[RuleEditor] = None
        self.toast = Toast(self.assets)

        self.running = True
        self._caption_elapsed = 0.0
        self._result_queue: queue.Queue = queue.Queue()
        self._judge_generation = 0
        self._judge_cancel: Optional[threading.Event] = None
        self.judging = False

    def _startup_program(self) -> Program:
        try:
            return load_sample_program()
        except (OSError, ProgramError):
            return Program()

    # ------------------------------------------------------------------ program
    def _invalidate_results(self) -> None:
        self._judge_generation += 1
        if self._judge_cancel is not None:
            self._judge_cancel.set()
        self._judge_cancel = None
        self.judging = False
        self.results = [None] * len(self.mazes)
        self.errors = [None] * len(self.mazes)
        self.detail_panel.reset()

    def _replace_program(self, program: Program, message: Optional[str] = None) -> None:
        self.program = program
        self.command_panel.reset()
        self._invalidate_results()
        if message:
            self.toast.show(message)

    def load_reference(self) -> None:
        try:
            program = load_reference_program()
        except (OSError, ProgramError) as exc:
            self.toast.show(f"载入正解失败：{exc}", duration=4.0)
            return
        self._replace_program(program, f"已载入正解（{len(program)} 条指令）")

    # ------------------------------------------------------------------ judging
    def submit_answers(self) -> None:
        if self.judging:
            self.toast.show("正在判题，请稍候")
            return
        self._judge_generation += 1
        generation = self._judge_generation
        cancel_event = threading.Event()
        self._judge_cancel = cancel_event
        self.judging = True
        self.results = [None] * len(self.mazes)
        self.errors = [None] * len(self.mazes)
        snapshot = self.program.snapshot()
        worker = threading.Thread(
            target=self._judge_worker,
            args=(generation, snapshot, cancel_event),
            name="ioi-judge",
            daemon=True,
        )
        worker.start()

    def _judge_worker(self, generation: int, program: Program, cancel_event: threading.Event) -> None:
        try:
            for index, maze in enumerate(self.mazes):
                if cancel_event.is_set():
                    return
                result = Simulation(maze, program, cancel_event=cancel_event).evaluate(cancel_event)
                if cancel_event.is_set():
                    return
                self._result_queue.put((generation, index, result))
            self._result_queue.put((generation, None, None))
        except Exception as exc:  # keep a bad rule from killing the worker silently
            if not cancel_event.is_set():
                self._result_queue.put((generation, -1, f"判题出错：{exc}"))
                self._result_queue.put((generation, None, None))

    def _process_judge_queue(self) -> None:
        while True:
            try:
                generation, index, result = self._result_queue.get_nowait()
            except queue.Empty:
                return
            if generation != self._judge_generation:
                continue
            if index is None:
                self.judging = False
                self._judge_cancel = None
                self._show_judge_summary()
                continue
            if index == -1:
                self.toast.show(str(result), duration=4.0)
                continue
            self.results[index] = result
            self.errors[index] = None if result == AC else result

    def _show_judge_summary(self) -> None:
        counts = Counter(self.results)
        ac = counts.get(AC, 0)
        pc = counts.get(PARTIAL, 0)
        wa = len(self.mazes) - ac - pc
        if wa == 0 and pc == 0:
            self.toast.show(f"判题完成：{ac} / {len(self.mazes)} AC")
        else:
            self.toast.show(f"判题完成：{ac} AC / {pc} PC / {wa} WA", duration=3.5)

    # ------------------------------------------------------------------ navigation
    def open_test(self, index: int) -> None:
        self.active_tab = 1
        self.detail_panel.set_test(index)

    def _set_tab(self, index: int) -> None:
        self.active_tab = index

    # ------------------------------------------------------------------ editing
    def open_new_rule(self) -> None:
        self.detail_panel.playing = False
        self.editor = RuleEditor(
            self.assets,
            self.colors,
            rule=None,
            index=None,
            on_save=self._save_rule,
            on_delete=self._delete_rule,
            on_close=self._close_editor,
        )

    def open_edit_rule(self, index: int) -> None:
        if not 0 <= index < len(self.program):
            return
        self.detail_panel.playing = False
        self.editor = RuleEditor(
            self.assets,
            self.colors,
            rule=self.program.rules[index],
            index=index,
            on_save=self._save_rule,
            on_delete=self._delete_rule,
            on_close=self._close_editor,
        )

    def _save_rule(self, index: Optional[int], rule) -> Optional[str]:
        try:
            if index is None:
                self.program.append(rule)
                self.command_panel.scroll_to_end()
            else:
                self.program.replace(index, rule)
        except ProgramError as exc:
            return "已经有相同状态数组的指令" if str(exc) == "Same state array" else str(exc)
        self._invalidate_results()
        self.toast.show("已添加指令" if index is None else "已更新指令")
        return None

    def _delete_rule(self, index: Optional[int]) -> None:
        if index is None or not 0 <= index < len(self.program):
            return
        try:
            self.program.remove(index)
        except ProgramError:
            return
        self._invalidate_results()
        self.toast.show("已删除指令")

    def _close_editor(self) -> None:
        self.editor = None

    # ------------------------------------------------------------------ events
    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return
        if self.editor is not None:
            self.editor.handle_event(event)
            return

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if SUBMIT_RECT.collidepoint(event.pos):
                self.submit_answers()
                return
            if ANSWER_RECT.collidepoint(event.pos):
                self.load_reference()
                return
            for index, rect in enumerate(TAB_RECTS):
                if rect.collidepoint(event.pos):
                    self._set_tab(index)
                    return

        if event.type == pygame.MOUSEWHEEL:
            if self.active_tab == 0:
                self.tests_panel.handle_event(event)
            self.command_panel.handle_event(event)
            return

        if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONUP):
            self.command_panel.handle_event(event)
            return

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if self.active_tab == 0:
                    self.tests_panel.handle_event(event)
                else:
                    self.detail_panel.handle_event(event)
            self.command_panel.handle_event(event)

    # ------------------------------------------------------------------ frame
    def update(self, dt: float) -> None:
        self._process_judge_queue()
        if self.active_tab == 1 and self.editor is None:
            self.detail_panel.update(dt)
        self._caption_elapsed += dt
        if self._caption_elapsed >= CAPTION_INTERVAL:
            self._caption_elapsed = 0.0
            fps = round(self.clock.get_fps())
            pygame.display.set_caption(f"{APP_TITLE} — {fps} FPS")

    def draw(self) -> None:
        mouse_pos = pygame.mouse.get_pos()
        self.screen.fill(WINDOW_BG)
        self.screen.blit(self.assets.header_surface, HEADER_RECT)

        title = self.assets.text(APP_TITLE, FONT_SIZE_TITLE, (255, 255, 255))
        self.screen.blit(title, title.get_rect(midleft=(25, 25)))
        draw_pill_button(
            self.screen,
            self.assets,
            SUBMIT_RECT,
            "判题中" if self.judging else "提交答案",
            SUBMIT_RECT.collidepoint(mouse_pos),
            disabled=self.judging,
        )
        draw_pill_button(
            self.screen,
            self.assets,
            ANSWER_RECT,
            "生成正解",
            ANSWER_RECT.collidepoint(mouse_pos),
        )

        draw_tab_bar(self.screen, self.assets, TAB_RECTS, self.active_tab, mouse_pos)
        pygame.draw.rect(self.screen, WHITE, CONTENT_RECT, border_radius=4)
        if self.active_tab == 0:
            self.tests_panel.draw(self.screen)
        else:
            self.detail_panel.draw(self.screen)
        self.command_panel.draw(self.screen)

        if self.editor is not None:
            self.editor.draw(self.screen)
        self.toast.draw(self.screen)

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(TARGET_FPS) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()
        self.shutdown()

    def shutdown(self) -> None:
        if self._judge_cancel is not None:
            self._judge_cancel.set()
        pygame.quit()
