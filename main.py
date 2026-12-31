"""Run the IOI2023 robot contest simulator."""

from __future__ import annotations

import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.app import App


def main() -> None:
    App().run()


if __name__ == "__main__":
    main()
