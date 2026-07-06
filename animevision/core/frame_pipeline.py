"""Frame normalization pipeline for M1."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

import numpy as np

__all__ = ["FrameContext", "FramePipeline"]


@dataclass
class FrameContext:
    """Normalized frame data passed downstream.

    Attributes:
        image_bgr: BGR frame for OpenCV display.
        image_rgb: RGB copy for future vision trackers.
        dt: Seconds since the previous processed frame.
        frame_index: Zero-based processed-frame index.
        timestamp: Monotonic timestamp from ``time.perf_counter``.
    """

    image_bgr: np.ndarray
    image_rgb: np.ndarray
    dt: float
    frame_index: int
    timestamp: float


class FramePipeline:
    """Mirror frames, convert BGR to RGB, and compute ``dt``."""

    def __init__(self, mirror: bool = True) -> None:
        """Create a frame pipeline.

        Args:
            mirror: Whether to horizontally mirror frames for selfie view.
        """
        self._mirror = mirror
        self._last_timestamp: float | None = None
        self._frame_index = 0

    def process(self, raw: np.ndarray) -> FrameContext:
        """Normalize a raw BGR frame into a ``FrameContext``."""
        import cv2

        timestamp = perf_counter()
        dt = 0.0 if self._last_timestamp is None else timestamp - self._last_timestamp
        self._last_timestamp = timestamp

        image_bgr = cv2.flip(raw, 1) if self._mirror else raw.copy()
        image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        ctx = FrameContext(
            image_bgr=image_bgr,
            image_rgb=image_rgb,
            dt=dt,
            frame_index=self._frame_index,
            timestamp=timestamp,
        )
        self._frame_index += 1
        return ctx
