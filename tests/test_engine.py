"""Tests for the pygame-free simulator logic."""

from __future__ import annotations

import unittest
from unittest import mock

from game import engine
from game.engine import (
    AC,
    CANCELLED,
    INVALID_MOVE,
    PARTIAL,
    TOO_MANY_STEPS,
    WRONG_OUTPUT,
    Maze,
    Program,
    ProgramError,
    Rule,
    Simulation,
    evaluate_all,
)
from game.resources import (
    load_alternative_program,
    load_mazes,
    load_reference_program,
    load_sample_program,
)


class ProgramTests(unittest.TestCase):
    def test_sample_program_loads(self):
        program = load_sample_program()
        self.assertEqual(len(program), 4)
        self.assertEqual(program.rules[0].parts, (0, -2, -1, 0, -2, 1, "E"))
        self.assertEqual(program.max_rule_color, 1)

    def test_blank_lines_and_crlf_are_accepted(self):
        program = Program.from_text("\r\n0 -2 -1 0 -2 1 E\r\n\r\n0 1 -1 0 -2 1 E\r\n")
        self.assertEqual(len(program), 2)

    def test_invalid_rule_values(self):
        with self.assertRaises(ProgramError):
            Rule((20, 0, 0, 0, 0), 1, "E")
        with self.assertRaises(ProgramError):
            Rule((0, 0, 0, 0, 0), 20, "E")
        with self.assertRaises(ProgramError):
            Rule((0, 0, 0, 0, 0), 1, "X")

    def test_invalid_and_duplicate_lines(self):
        with self.assertRaises(ProgramError):
            Program.from_text("0 0 0 0 0 1")
        with self.assertRaises(ProgramError):
            Program.from_text("0 0 0 0 0 1 X")
        with self.assertRaises(ProgramError):
            Program.from_text("0 0 0 0 0 1 E\n0 0 0 0 0 2 S")

    def test_replace_and_remove_rules(self):
        program = load_sample_program()
        old = program.rules[0]
        changed = Rule(old.cells, 5, "H")
        program.replace(0, changed)
        self.assertEqual(program.table[old.state_key], (5, "H"))
        with self.assertRaises(ProgramError):
            program.replace(0, program.rules[1])
        removed = program.remove(0)
        self.assertEqual(removed.color, 5)
        self.assertEqual(len(program), 3)

    def test_snapshot_is_independent(self):
        program = load_sample_program()
        snapshot = program.snapshot()
        program.replace(0, Rule(program.rules[0].cells, 9, "T"))
        self.assertEqual(snapshot.rules[0].color, 1)


class MazeTests(unittest.TestCase):
    def test_all_twenty_tests_load(self):
        mazes = load_mazes()
        self.assertEqual(len(mazes), 20)
        self.assertEqual((mazes[0].height, mazes[0].width), (2, 3))
        self.assertEqual(mazes[0].cells, ((0, 0, 0), (-1, -1, 0)))

    def test_trailing_marker_is_ignored(self):
        maze = Maze.from_text("2 3\n0 0 0\n1 1 0\nt\n")
        self.assertEqual((maze.height, maze.width), (2, 3))
        self.assertEqual(maze.cells[1], (-1, -1, 0))

    def test_invalid_maze(self):
        with self.assertRaises(ProgramError):
            Maze.from_text("2 3\n0 0\n1 1 0\n")
        with self.assertRaises(ProgramError):
            Maze.from_text("0 0\n")


class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.mazes = load_mazes()
        self.program = load_sample_program()

    def test_sample_runs_the_first_test(self):
        simulation = Simulation(self.mazes[0], self.program)
        self.assertEqual(list(simulation.run()), [(1, 1, 2), (2, 1, 3), (3, 2, 3)])
        self.assertTrue(simulation.finished)
        self.assertEqual(simulation.result, "finished")
        self.assertEqual((simulation.x, simulation.y), (2, 3))
        self.assertEqual(Simulation(self.mazes[0], self.program).evaluate(), AC)

    def test_sample_fails_the_rest(self):
        self.assertEqual(Simulation(self.mazes[1], self.program).evaluate(), WRONG_OUTPUT)

    def test_invalid_move(self):
        initial = self.mazes[0]
        rule = Rule((0, -2, -1, 0, -2), 1, "W")
        result = Simulation(initial, Program([rule])).evaluate()
        self.assertEqual(result, INVALID_MOVE)

    def test_step_limit(self):
        rule = Rule((0, -2, -1, 0, -2), 0, "H")
        program = Program([rule])
        with mock.patch.object(engine, "STEP_LIMIT", 10):
            self.assertEqual(Simulation(self.mazes[0], program).evaluate(), TOO_MANY_STEPS)

    def test_cancellation(self):
        import threading

        cancel = threading.Event()
        cancel.set()
        simulation = Simulation(self.mazes[0], self.program, cancel_event=cancel)
        self.assertEqual(simulation.evaluate(cancel), CANCELLED)

    def test_no_matching_rule_stops_by_default(self):
        program = Program()
        simulation = Simulation(self.mazes[0], program)
        self.assertEqual(list(simulation.run()), [])
        self.assertEqual(simulation.result, "finished")
        self.assertEqual(simulation.evaluate(), WRONG_OUTPUT)


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mazes = load_mazes()

    def test_reference_answers_are_accepted(self):
        self.assertEqual(evaluate_all(self.mazes, load_reference_program()), [AC] * 20)
        self.assertEqual(evaluate_all(self.mazes, load_alternative_program()), [AC] * 20)

    def test_partial_outcome(self):
        # A valid shortest path with an extra off-path cell painted colour 2
        # loses the "all final colours are 1" point: six points remain, i.e. PC.
        maze = Maze.from_text("2 3\n0 0 0\n0 0 0\n", "partial")
        rules = [
            Rule((0, -2, 0, 0, -2), 1, "E"),
            Rule((0, 1, 0, 0, -2), 1, "S"),
            Rule((0, 0, -2, 0, 1), 2, "N"),
            Rule((1, 1, 2, 0, -2), 1, "E"),
            Rule((0, 1, 0, -2, -2), 1, "S"),
            Rule((0, 2, -2, -2, 1), 1, "T"),
        ]
        simulation = Simulation(maze, Program(rules))
        self.assertEqual(simulation.evaluate(), PARTIAL)
        self.assertEqual(simulation.max_color, 2)


if __name__ == "__main__":
    unittest.main()
