"""Validated OpenCV MP4 recording with explicit lifecycle management."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np

__all__ = ["VideoRecorder"]


class VideoRecorder:
    """Write fixed-resolution BGR frames to a playable MP4 file."""

    def __init__(self, codec: str = "mp4v") -> None:
        """Create an inactive recorder using a four-character codec."""
        if len(codec) != 4:
            raise ValueError("codec must contain exactly four characters")
        self._codec = codec
        self._writer: Any | None = None
        self._size = (0, 0)
        self._path: Path | None = None
        self._frame_count = 0

    @property
    def active(self) -> bool:
        """Return whether a writer is currently open."""
        return self._writer is not None

    @property
    def path(self) -> Path | None:
        """Return the current or most recently completed output path."""
        return self._path

    @property
    def frame_count(self) -> int:
        """Return the number of frames written in the current session."""
        return self._frame_count

    def start(self, path: str | Path, size: tuple[int, int], fps: int) -> None:
        """Open a new video file, replacing no active recording."""
        if self.active:
            raise RuntimeError("recording is already active")
        width, height = size
        if width <= 0 or height <= 0 or fps <= 0:
            raise ValueError("size and fps must be positive")
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*self._codec)
        writer = cv2.VideoWriter(str(output), fourcc, float(fps), (width, height))
        if not writer.isOpened():
            writer.release()
            raise RuntimeError(f"could not open video writer for {output}")
        self._writer = writer
        self._size = size
        self._path = output
        self._frame_count = 0

    def write(self, frame: np.ndarray) -> None:
        """Append one BGR frame after validating its dimensions."""
        if self._writer is None:
            return
        expected_width, expected_height = self._size
        if frame.shape[:2] != (expected_height, expected_width) or frame.ndim != 3:
            raise ValueError(
                f"frame shape {frame.shape} does not match recording size {self._size}"
            )
        self._writer.write(frame)
        self._frame_count += 1

    def stop(self) -> Path | None:
        """Flush and close the writer, returning the output path."""
        if self._writer is not None:
            self._writer.release()
            self._writer = None
        return self._path
