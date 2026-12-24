"""Bounded, downscaled animated GIF export using Pillow."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np

__all__ = ["GifExporter"]


class GifExporter:
    """Collect a short sampled loop and encode it as an optimized GIF."""

    def __init__(self) -> None:
        """Create an inactive exporter without importing Pillow yet."""
        self._frames: list[Any] = []
        self._path: Path | None = None
        self._input_index = 0
        self._sample_every = 1
        self._max_frames = 0
        self._output_size = (0, 0)
        self._frame_duration_ms = 0
        self._active = False

    @property
    def active(self) -> bool:
        """Return whether frames are currently being collected."""
        return self._active

    @property
    def frame_count(self) -> int:
        """Return the number of sampled GIF frames held in memory."""
        return len(self._frames)

    def start(
        self,
        path: str | Path,
        size: tuple[int, int],
        duration_s: float,
        *,
        fps: int = 12,
        source_fps: int = 30,
        max_width: int = 640,
    ) -> None:
        """Begin bounded frame collection for a looping GIF."""
        if self._active:
            raise RuntimeError("GIF capture is already active")
        width, height = size
        if min(width, height, fps, source_fps, max_width) <= 0 or duration_s <= 0.0:
            raise ValueError("size, duration, fps, source_fps, and max_width must be positive")
        scale = min(1.0, max_width / width)
        self._output_size = (max(1, int(width * scale)), max(1, int(height * scale)))
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._sample_every = max(1, round(source_fps / fps))
        self._max_frames = max(1, int(duration_s * fps))
        self._frame_duration_ms = max(1, round(1000 / fps))
        self._input_index = 0
        self._frames.clear()
        self._active = True

    def write(self, frame: np.ndarray) -> bool:
        """Sample a BGR frame, returning true once the duration cap is reached."""
        if not self._active:
            return False
        if len(self._frames) >= self._max_frames:
            return True
        should_sample = self._input_index % self._sample_every == 0
        self._input_index += 1
        if not should_sample:
            return False
        from PIL import Image

        resized = cv2.resize(frame, self._output_size, interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        self._frames.append(Image.fromarray(rgb, mode="RGB"))
        return len(self._frames) >= self._max_frames

    def stop(self) -> Path | None:
        """Encode collected frames and clear memory."""
        self._active = False
        if not self._frames or self._path is None:
            self._frames.clear()
            return self._path
        first, remaining = self._frames[0], self._frames[1:]
        first.save(
            self._path,
            save_all=True,
            append_images=remaining,
            duration=self._frame_duration_ms,
            loop=0,
            optimize=True,
            disposal=2,
        )
        self._frames.clear()
        return self._path
