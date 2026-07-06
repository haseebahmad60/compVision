"""Camera capture adapters for M1.

``CameraManager`` owns a real OpenCV ``VideoCapture``. ``FakeCamera`` provides
deterministic synthetic frames for ``--demo`` and tests, so CI never needs a
webcam.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from animevision.utils.logger import get_logger

__all__ = ["CameraManager", "FakeCamera"]

logger = get_logger(__name__)

_FONT_SCALE = 0.8
_TEXT_THICKNESS = 2


class CameraManager:
    """OpenCV-backed camera wrapper with soft failure semantics."""

    def __init__(self, index: int, width: int, height: int, fps: int) -> None:
        """Create a camera manager.

        Args:
            index: Camera device index.
            width: Requested capture width.
            height: Requested capture height.
            fps: Requested capture FPS.
        """
        self.index = index
        self.width = width
        self.height = height
        self.fps = fps
        self._capture: object | None = None

    def start(self) -> None:
        """Open the configured camera and apply capture properties."""
        import cv2

        capture = cv2.VideoCapture(self.index)
        if not capture.isOpened():
            capture.release()
            raise RuntimeError(f"Could not open camera index {self.index}")

        capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        capture.set(cv2.CAP_PROP_FPS, self.fps)
        self._capture = capture
        logger.info("Camera opened at index %s", self.index)

    def read(self) -> np.ndarray | None:
        """Return the next BGR frame, or None on a dropped frame."""
        if self._capture is None:
            raise RuntimeError("CameraManager.start() must be called before read()")

        ok, frame = self._capture.read()
        if not ok or frame is None:
            logger.warning("Camera frame dropped")
            return None
        return frame

    def release(self) -> None:
        """Release the camera if it is open."""
        if self._capture is not None:
            self._capture.release()
            self._capture = None
            logger.info("Camera released")


@dataclass
class FakeCamera:
    """Deterministic camera replacement used by ``python main.py --demo``."""

    width: int
    height: int
    fps: int

    def __post_init__(self) -> None:
        self._frame_index = 0
        self._frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)

    def start(self) -> None:
        """Start the fake camera."""
        logger.info("FakeCamera started at %sx%s @ %s fps", self.width, self.height, self.fps)

    def read(self) -> np.ndarray:
        """Return a synthetic BGR frame with visible motion."""
        import cv2

        self._frame.fill(18)
        bar_width = max(1, self.width // 8)
        x_pos = (self._frame_index * max(1, self.width // 120)) % self.width
        x_end = min(self.width, x_pos + bar_width)
        self._frame[:, x_pos:x_end] = (80, 180, 240)
        cv2.putText(
            self._frame,
            f"AnimeVision demo frame {self._frame_index}",
            (24, max(48, self.height // 12)),
            cv2.FONT_HERSHEY_SIMPLEX,
            _FONT_SCALE,
            (245, 245, 245),
            _TEXT_THICKNESS,
            cv2.LINE_AA,
        )
        self._frame_index += 1
        return self._frame

    def release(self) -> None:
        """Release the fake camera."""
        logger.info("FakeCamera released")
