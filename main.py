"""AnimeVision AI entry point."""

from __future__ import annotations

import argparse

from animevision.app import App


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Run AnimeVision AI.")
    parser.add_argument("--demo", action="store_true", help="Run with a deterministic fake camera.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    App(demo=args.demo).run()
