"""Lightweight frame and stage timing for M1."""

from __future__ import annotations

from collections import deque
from time import perf_counter

import numpy as np

__all__ = ["PerformanceMonitor"]

_FPS_WINDOW = 60


class PerformanceMonitor:
    """Track per-stage durations and rolling FPS."""

    def __init__(self, warn_stage_ms: float = 15.0) -> None:
        """Create a performance monitor."""
        self.warn_stage_ms = warn_stage_ms
        self.frame_index = 0
        self._active: dict[str, float] = {}
        self._stage_ms: dict[str, float] = {}
        self._frame_times: deque[float] = deque(maxlen=_FPS_WINDOW)

    @property
    def stage_ms(self) -> dict[str, float]:
        """Most recent per-stage timings in milliseconds."""
        return dict(self._stage_ms)

    def tic(self, stage: str) -> None:
        """Start timing ``stage``."""
        self._active[stage] = perf_counter()

    def toc(self, stage: str) -> None:
        """Stop timing ``stage`` and store its duration."""
        start = self._active.pop(stage, None)
        if start is None:
            return
        self._stage_ms[stage] = (perf_counter() - start) * 1000.0

    def mark_frame(self, timestamp: float | None = None) -> None:
        """Record that one frame has completed."""
        self._frame_times.append(perf_counter() if timestamp is None else timestamp)
        self.frame_index += 1

    def fps(self) -> float:
        """Return rolling frames per second."""
        if len(self._frame_times) < 2:
            return 0.0
        elapsed = self._frame_times[-1] - self._frame_times[0]
        if elapsed <= 0.0:
            return 0.0
        return (len(self._frame_times) - 1) / elapsed

    def draw(self, frame: np.ndarray) -> None:
        """Draw basic performance text onto ``frame``."""
        import cv2

        cv2.putText(
            frame,
            f"FPS: {self.fps():5.1f}",
            (12, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
