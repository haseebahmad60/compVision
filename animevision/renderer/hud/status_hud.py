"""Basic M1 status HUD."""

from __future__ import annotations

import numpy as np

from animevision.core.performance_monitor import PerformanceMonitor

__all__ = ["StatusHud"]

_TEXT_COLOR = (255, 255, 255)
_SHADOW_COLOR = (0, 0, 0)


class StatusHud:
    """Draw FPS, frame index, and active power text."""

    def __init__(self, perf: PerformanceMonitor) -> None:
        """Create a HUD bound to a performance monitor."""
        self._perf = perf

    def draw(self, frame: np.ndarray, active_power: str | None = None) -> None:
        """Draw the status HUD onto a BGR frame."""
        import cv2

        lines = [
            f"FPS: {self._perf.fps():5.1f}",
            f"Frame: {self._perf.frame_index}",
            f"Power: {active_power or 'none'}",
        ]
        for row, text in enumerate(lines):
            y = 28 + row * 26
            cv2.putText(
                frame,
                text,
                (12, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                _SHADOW_COLOR,
                4,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame,
                text,
                (12, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                _TEXT_COLOR,
                2,
                cv2.LINE_AA,
            )
