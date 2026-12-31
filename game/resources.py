"""Paths and loaders for the bundled fonts, images and data files."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .engine import Maze, Program


ROOT = Path(__file__).resolve().parent.parent
ASSET_DIR = ROOT / "assets"
FONT_DIR = ASSET_DIR / "fonts"
FONT_PATH = FONT_DIR / "HarmonyOS_Regular.ttf"
IMAGE_DIR = ASSET_DIR / "images"
DATA_DIR = ROOT / "data"
TEST_DIR = DATA_DIR / "tests"
SAMPLE_ANSWER_PATH = DATA_DIR / "sample_answer.txt"
REFERENCE_ANSWER_PATH = DATA_DIR / "reference" / "answer.txt"
ALTERNATIVE_ANSWER_PATH = DATA_DIR / "reference" / "answer_alt.txt"


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) != 6:
        raise ValueError(f"invalid colour: {value!r}")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def load_colors(path: Path | None = None) -> dict[int, tuple[int, int, int]]:
    """Load ``#rrggbb code`` pairs used by the maze renderer."""

    path = path or DATA_DIR / "colors.txt"
    colors: dict[int, tuple[int, int, int]] = {}
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        fields = line.split()
        if len(fields) != 2:
            raise ValueError(f"{path.name}:{line_number}: invalid colour line")
        colors[int(fields[1])] = hex_to_rgb(fields[0])
    return colors


def test_paths() -> list[Path]:
    return sorted(TEST_DIR.glob("robot*.txt"))


def load_mazes() -> list[Maze]:
    return [Maze.from_path(path) for path in test_paths()]


def load_sample_program() -> Program:
    return Program.from_path(SAMPLE_ANSWER_PATH)


def load_reference_program() -> Program:
    return Program.from_path(REFERENCE_ANSWER_PATH)


def load_alternative_program() -> Program:
    return Program.from_path(ALTERNATIVE_ANSWER_PATH)


def iter_test_files() -> Iterable[Path]:
    return iter(test_paths())
