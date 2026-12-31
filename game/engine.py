"""Pure game logic for the IOI2023 robot contest simulator.

This module does not import pygame.  A maze is immutable; a :class:`Program`
is a list of rules with a hash table for fast lookup; a :class:`Simulation`
keeps the working grid while the robot runs.  Both the detail view and the
judge use the same simulation code, so what you see is what is checked.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, Optional, Sequence

STATE_MIN = -2
STATE_MAX = 19
TABLE_BASE = 22
STEP_LIMIT = 500_000
ACTIONS = ("H", "W", "S", "E", "N", "T")
MOVES = {"W": (0, -1), "S": (1, 0), "E": (0, 1), "N": (-1, 0)}

# Evaluation outcomes.  These strings are also shown in the UI, so keep the
# wording of the original checker.
AC = "AC"
PARTIAL = "PC（部分正确）"
INVALID_MOVE = "Invalid move"
WRONG_OUTPUT = "Output isn't correct"
TOO_MANY_STEPS = "Too many steps"
CANCELLED = "Cancelled"
FINISHED = "finished"


class ProgramError(ValueError):
    """Raised when a rule file or a rule cannot be parsed."""


@dataclass(frozen=True)
class Rule:
    """One row of the rule table.

    ``cells`` stores (centre, west, south, east, north), the same order as
    the original five-dimensional state array.  A rule recolours the current
    cell to ``color`` and then performs ``action``.
    """

    cells: tuple[int, int, int, int, int]
    color: int
    action: str

    def __post_init__(self) -> None:
        if len(self.cells) != 5:
            raise ProgramError("Invalid array")
        if any(not STATE_MIN <= value <= STATE_MAX for value in self.cells):
            raise ProgramError("Invalid array")
        if not 0 <= self.color <= 19:
            raise ProgramError("Invalid color")
        if self.action not in ACTIONS:
            raise ProgramError("Invalid action")

    @property
    def state_key(self) -> int:
        """Pack the five state values into one integer in base 22."""

        key = self.cells[0] + 2
        for value in self.cells[1:]:
            key = key * TABLE_BASE + value + 2
        return key

    @property
    def parts(self) -> tuple[int, int, int, int, int, int, str]:
        """Row in the original text format."""

        return (*self.cells, self.color, self.action)


def _parse_rule(line: str) -> Rule:
    fields = line.split()
    if len(fields) != 7:
        raise ProgramError("Invalid array")
    try:
        values = [int(value) for value in fields[:6]]
    except ValueError as exc:
        raise ProgramError("Invalid array") from exc
    return Rule(tuple(values[:5]), values[5], fields[6])  # type: ignore[arg-type]


class Program:
    """An ordered rule list plus a fast state-array lookup table."""

    def __init__(self, rules: Iterable[Rule] = ()) -> None:
        self.rules: list[Rule] = []
        self.table: dict[int, tuple[int, str]] = {}
        self.max_rule_color = 0
        for rule in rules:
            self.append(rule)

    @classmethod
    def from_text(cls, text: str) -> "Program":
        rules = []
        seen: set[int] = set()
        for line_number, raw_line in enumerate(text.splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                rule = _parse_rule(line)
            except ProgramError as exc:
                raise ProgramError(f"第 {line_number} 行：{exc}") from exc
            if rule.state_key in seen:
                raise ProgramError(f"第 {line_number} 行：Same state array")
            seen.add(rule.state_key)
            rules.append(rule)
        return cls(rules)

    @classmethod
    def from_path(cls, path: str | Path) -> "Program":
        return cls.from_text(Path(path).read_text(encoding="utf-8"))

    def append(self, rule: Rule) -> None:
        if rule.state_key in self.table:
            raise ProgramError("Same state array")
        self.rules.append(rule)
        self.table[rule.state_key] = (rule.color, rule.action)
        self.max_rule_color = max(self.max_rule_color, rule.color)

    def replace(self, index: int, rule: Rule) -> None:
        old = self.rules[index]
        if rule.state_key != old.state_key and rule.state_key in self.table:
            raise ProgramError("Same state array")
        del self.table[old.state_key]
        self.rules[index] = rule
        self.table[rule.state_key] = (rule.color, rule.action)
        self.max_rule_color = max((item.color for item in self.rules), default=0)

    def remove(self, index: int) -> Rule:
        rule = self.rules.pop(index)
        del self.table[rule.state_key]
        self.max_rule_color = max((item.color for item in self.rules), default=0)
        return rule

    def snapshot(self) -> "Program":
        """Independent copy for a background judge or a detail simulation."""

        return Program(self.rules)

    def __len__(self) -> int:
        return len(self.rules)

    def __iter__(self) -> Iterator[Rule]:
        return iter(self.rules)


@dataclass
class Maze:
    """A robot maze.  Cell rows/columns are one-based in the rules."""

    name: str
    height: int
    width: int
    cells: tuple[tuple[int, ...], ...]

    def __post_init__(self) -> None:
        if self.height < 1 or self.width < 1:
            raise ProgramError("Invalid maze size")
        if len(self.cells) != self.height:
            raise ProgramError("Invalid maze size")
        for row in self.cells:
            if len(row) != self.width:
                raise ProgramError("Invalid maze size")
            if any(value < STATE_MIN or value > STATE_MAX for value in row):
                raise ProgramError("Invalid maze cell")

    @classmethod
    def from_text(cls, text: str, name: str = "") -> "Maze":
        lines = text.splitlines()
        if len(lines) < 1:
            raise ProgramError("Invalid maze file")
        try:
            height, width = (int(value) for value in lines[0].split()[:2])
        except (ValueError, TypeError) as exc:
            raise ProgramError("Invalid maze file") from exc
        if height < 1 or width < 1 or len(lines) < height + 1:
            raise ProgramError("Invalid maze file")
        rows: list[tuple[int, ...]] = []
        for line in lines[1 : height + 1]:
            try:
                # The maze files use 0 for a free cell and 1 for a blocked
                # cell.  The checker's internal colour codes are 0 and -1.
                row = tuple(-int(value) for value in line.split())
            except ValueError as exc:
                raise ProgramError("Invalid maze cell") from exc
            if len(row) != width:
                raise ProgramError("Invalid maze size")
            rows.append(row)
        return cls(name, height, width, tuple(rows))

    @classmethod
    def from_path(cls, path: str | Path) -> "Maze":
        path = Path(path)
        return cls.from_text(path.read_text(encoding="utf-8"), name=path.stem)

    @property
    def base_grid(self) -> list[list[int]]:
        """The maze on a canvas padded with state ``-2`` boundary cells."""

        grid = [[-2] * (self.width + 2) for _ in range(self.height + 2)]
        for row_index, row in enumerate(self.cells, start=1):
            for column_index, value in enumerate(row, start=1):
                grid[row_index][column_index] = value
        return grid

    def bounds(self) -> tuple[int, int]:
        return self.height, self.width


class Simulation:
    """One run of a program, with a working grid for the detail view."""

    def __init__(
        self,
        maze: Maze,
        program: Program,
        cancel_event=None,
    ) -> None:
        self.maze = maze
        self.program = program
        self.cancel_event = cancel_event
        self.grid = maze.base_grid
        self.x = 1
        self.y = 1
        self.steps = 0
        self.max_color = 0
        self.result: Optional[str] = None
        self.finished = False

    def _lookup(self) -> tuple[int, str]:
        grid = self.grid
        x, y = self.x, self.y
        center = grid[x][y]
        west = grid[x][y - 1]
        south = grid[x + 1][y]
        east = grid[x][y + 1]
        north = grid[x - 1][y]
        key = ((((center + 2) * TABLE_BASE + west + 2) * TABLE_BASE + south + 2)
               * TABLE_BASE + east + 2) * TABLE_BASE + north + 2
        rule = self.program.table.get(key)
        if rule is None:
            return 0, "T"
        return rule

    def _finish(self, result: str) -> str:
        self.finished = True
        self.result = result
        return result

    def advance(self) -> Optional[str]:
        """Apply the next rule.

        Returns ``None`` while the run continues, otherwise the final result
        (``"finished"``, an error string, or ``"Cancelled"``).
        """

        if self.finished:
            return self.result
        if self.cancel_event is not None and self.cancel_event.is_set():
            return self._finish(CANCELLED)
        if self.steps >= STEP_LIMIT:
            return self._finish(TOO_MANY_STEPS)

        self.steps += 1
        color, action = self._lookup()
        self.grid[self.x][self.y] = color
        if color > self.max_color:
            self.max_color = color

        if action == "T":
            return self._finish(FINISHED)
        if action == "H":
            return None

        dx, dy = MOVES[action]
        new_x, new_y = self.x + dx, self.y + dy
        if self.grid[new_x][new_y] < 0:
            return self._finish(INVALID_MOVE)
        self.x, self.y = new_x, new_y
        return None

    def run(self) -> Iterator[tuple[int, int, int]]:
        """Yield (step, x, y) for each visible movement, like the old API."""

        while True:
            result = self.advance()
            if result is not None:
                if result == FINISHED:
                    return
                return result
            yield self.steps, self.x, self.y

    def evaluate(self, cancel_event=None) -> str:
        """Judge this run.

        ``cancel_event`` is polled periodically and makes background judging
        responsive when the user edits the program.
        """

        while not self.finished:
            if self.steps >= STEP_LIMIT:
                return TOO_MANY_STEPS
            if cancel_event is not None and cancel_event.is_set():
                return CANCELLED
            self.advance()
        if self.result != FINISHED:
            return self.result or TOO_MANY_STEPS

        grid = self.grid
        height, width = self.maze.bounds()
        if grid[1][1] != 1 or grid[height][width] != 1:
            return WRONG_OUTPUT

        # First BFS: the shortest possible route through non-blocked cells.
        distances = [[-1] * (width + 2) for _ in range(height + 2)]
        distances[1][1] = 1
        queue = deque([(1, 1)])
        while queue:
            x, y = queue.popleft()
            next_distance = distances[x][y] + 1
            for nx, ny in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
                if not (1 <= nx <= height and 1 <= ny <= width):
                    continue
                if grid[nx][ny] < 0 or distances[nx][ny] != -1:
                    continue
                distances[nx][ny] = next_distance
                queue.append((nx, ny))
        shortest = distances[height][width]

        one_count = 0
        highest_final_color = 0
        for row in range(1, height + 1):
            for column in range(1, width + 1):
                value = grid[row][column]
                if value == 1:
                    one_count += 1
                if value > highest_final_color:
                    highest_final_color = value
        if one_count != shortest:
            return WRONG_OUTPUT

        # Second BFS: the cells left with colour 1 must form that path.
        path_distances = [[-1] * (width + 2) for _ in range(height + 2)]
        path_distances[1][1] = 1
        queue = deque([(1, 1)])
        while queue:
            x, y = queue.popleft()
            next_distance = path_distances[x][y] + 1
            for nx, ny in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
                if not (1 <= nx <= height and 1 <= ny <= width):
                    continue
                if grid[nx][ny] != 1 or path_distances[nx][ny] != -1:
                    continue
                path_distances[nx][ny] = next_distance
                queue.append((nx, ny))
        if path_distances[height][width] != shortest:
            return WRONG_OUTPUT

        score = 1 if highest_final_color <= 1 else 0
        for maximum in (11, 10, 9, 8, 7, 6):
            if self.max_color <= maximum:
                score += 1
        return AC if score >= 7 else PARTIAL


def evaluate_all(
    mazes: Sequence[Maze],
    program: Program,
    cancel_event=None,
) -> list[str]:
    """Judge every test in order.  Used by tests and command-line tools."""

    snapshot = program.snapshot()
    results = []
    for maze in mazes:
        if cancel_event is not None and cancel_event.is_set():
            results.append(CANCELLED)
            continue
        results.append(Simulation(maze, snapshot, cancel_event=cancel_event).evaluate(cancel_event))
    return results
