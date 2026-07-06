"""AnimeVision AI entry point.

Usage:
    python main.py

This module stays intentionally minimal per ARCHITECTURE.md §13 ("main.py should
be ~3 lines; everything lives in animevision/"). All wiring happens inside
``App``.
"""

from animevision.app import App

if __name__ == "__main__":
    App().run()
