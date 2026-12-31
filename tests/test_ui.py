"""Headless smoke tests for the pygame interface and the HarmonyOS font."""

from __future__ import annotations

import os
import time
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

try:
    import pygame

    from game.app import App
    from game.config import (
        EDITOR_PALETTE_ORIGIN,
        EDITOR_STATE_RECTS,
        TAB_RECTS,
    )
    from game.resources import FONT_PATH
except ImportError:  # pragma: no cover - optional pygame dependency
    pygame = None
    App = None


def mouse_down(pos: tuple[int, int]) -> "pygame.event.Event":
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)


@unittest.skipIf(pygame is None, "pygame is not installed")
class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self.app = App()

    def tearDown(self):
        self.app.shutdown()

    def wait_for_judge(self):
        deadline = time.monotonic() + 10
        while self.app.judging and time.monotonic() < deadline:
            self.app.update(0.016)
            time.sleep(0.005)
        self.assertFalse(self.app.judging, "judge worker did not finish")

    def test_harmony_font_is_used(self):
        self.assertEqual(self.app.assets.font_path, FONT_PATH)
        font = self.app.assets.font(14)
        self.assertTrue(all(metric is not None for metric in font.metrics("测试点信息")))

    def test_initial_frame_draws_without_errors(self):
        self.app.draw()
        self.assertEqual(self.app.screen.get_size(), (700, 500))
        # The title bar is dark; the content background is light.  At least
        # make sure drawing has not left a blank surface.
        self.assertNotEqual(self.app.screen.get_at((5, 5))[:3], (0, 0, 0))

    def test_tab_and_card_clicks(self):
        self.app.handle_event(mouse_down(TAB_RECTS[1].center))
        self.assertEqual(self.app.active_tab, 1)
        self.app.handle_event(mouse_down(TAB_RECTS[0].center))
        self.assertEqual(self.app.active_tab, 0)
        self.app.handle_event(mouse_down((77, 167)))
        self.assertEqual(self.app.active_tab, 1)
        self.assertEqual(self.app.detail_panel.test_index, 0)

    def test_detail_step(self):
        self.app.open_test(0)
        self.app.detail_panel.advance_once()
        self.assertEqual(self.app.detail_panel.simulation.steps, 1)
        self.assertEqual(
            (self.app.detail_panel.simulation.x, self.app.detail_panel.simulation.y),
            (1, 2),
        )

    def test_editor_swatches_keep_inner_labels(self):
        self.app.open_new_rule()
        editor = self.app.editor
        # Colour 0 is white; its black "0" label must be on the tile.
        dark_pixels = 0
        for y in range(6, 34):
            for x in range(6, 34):
                if sum(editor.swatches[0].get_at((x, y))[:3]) < 200:
                    dark_pixels += 1
        self.assertGreater(dark_pixels, 10)
        # Boundary has a light "边界" label on its dark swatch.
        light_pixels = 0
        for y in range(6, 34):
            for x in range(14, 26):
                if sum(editor.swatches[-2].get_at((x, y))[:3]) > 600:
                    light_pixels += 1
        self.assertGreater(light_pixels, 10)

    def test_editor_state_tiles_and_z_do_not_overlap(self):
        self.app.open_new_rule()
        editor = self.app.editor
        rectangles = list(EDITOR_STATE_RECTS) + [editor.z_rect]
        for index, first in enumerate(rectangles):
            for second in rectangles[index + 1 :]:
                self.assertFalse(first.colliderect(second), (first, second))

    def test_editor_can_use_negative_neighbour(self):
        self.app.open_new_rule()
        self.app.handle_event(mouse_down(EDITOR_STATE_RECTS[1].center))  # west
        self.app.handle_event(mouse_down((EDITOR_PALETTE_ORIGIN[0] + 40, EDITOR_PALETTE_ORIGIN[1])))
        self.assertIsNotNone(self.app.editor)
        self.assertEqual(self.app.editor.cells[1], -1)

    def test_editor_rejects_negative_current_cell(self):
        self.app.open_new_rule()
        self.app.handle_event(mouse_down(EDITOR_STATE_RECTS[2].center))  # centre
        self.app.handle_event(mouse_down((EDITOR_PALETTE_ORIGIN[0] + 40, EDITOR_PALETTE_ORIGIN[1])))
        self.assertEqual(self.app.editor.cells[0], 0)
        self.assertIsNotNone(self.app.editor.error)
        self.assertIsNotNone(self.app.editor)

    def test_duplicate_rule_is_rejected(self):
        self.app.open_new_rule()
        editor = self.app.editor
        first = self.app.program.rules[0]
        editor.cells = list(first.cells)
        editor.color = first.color + 1
        editor.action = first.action
        editor._save()
        self.assertIsNotNone(self.app.editor)
        self.assertEqual(self.app.editor.error, "已经有相同状态数组的指令")

    def test_reference_judge_reaches_ac(self):
        self.app.load_reference()
        self.app.submit_answers()
        self.wait_for_judge()
        self.assertEqual(len(self.app.program), 18176)
        self.assertTrue(all(result == "AC" for result in self.app.results))
        self.assertTrue(all(error is None for error in self.app.errors))
        self.app.draw()


if __name__ == "__main__":
    unittest.main()
