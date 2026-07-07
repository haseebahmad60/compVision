"""MediaPipe Pose adapter."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from animevision.core.frame_pipeline import FrameContext
from animevision.utils.filters import OneEuroFilter
from animevision.utils.logger import get_logger
from animevision.vision.base_tracker import BaseTracker, Landmark

__all__ = ["PoseResult", "PoseTracker"]

logger = get_logger(__name__)


@dataclass
class PoseResult:
    """Detected body pose data independent of MediaPipe types."""

    landmarks: list[Landmark]
    detected: bool


class PoseTracker(BaseTracker[PoseResult]):
    """Track body pose landmarks from an RGB frame."""

    def __init__(
        self,
        min_detection_conf: float = 0.6,
        min_tracking_conf: float = 0.5,
        model_complexity: int = 0,
        smooth_landmarks: bool = True,
        one_euro_mincutoff: float = 1.0,
        one_euro_beta: float = 0.007,
        one_euro_dcutoff: float = 1.0,
    ) -> None:
        """Create a MediaPipe Pose tracker stub."""
        self._min_detection_conf = min_detection_conf
        self._min_tracking_conf = min_tracking_conf
        self._model_complexity = model_complexity
        self._pose = None
        self._initialized = False

        self._smooth_landmarks = smooth_landmarks
        self._filter_params = (one_euro_mincutoff, one_euro_beta, one_euro_dcutoff)
        self._filters: dict[tuple[int, str], OneEuroFilter] = {}
        self._prev_detected = False

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        os.environ.setdefault("MPLCONFIGDIR", str(Path("data/matplotlib").resolve()))
        import mediapipe as mp

        if not hasattr(mp, "solutions"):
            logger.warning("MediaPipe solutions API is unavailable; pose tracking disabled")
            self._pose = None
            return

        pose_module = mp.solutions.pose
        self._pose = pose_module.Pose(
            static_image_mode=False,
            model_complexity=self._model_complexity,
            min_detection_confidence=self._min_detection_conf,
            min_tracking_confidence=self._min_tracking_conf,
        )

    def update(self, ctx: FrameContext) -> PoseResult:
        """Return pose landmarks for ``ctx``."""
        self._ensure_initialized()
        if self._pose is None:
            return PoseResult(landmarks=[], detected=False)
        ctx.image_rgb.flags.writeable = False
        try:
            results = self._pose.process(ctx.image_rgb)
        finally:
            ctx.image_rgb.flags.writeable = True

        if results.pose_landmarks is None:
            self._prev_detected = False
            return PoseResult(landmarks=[], detected=False)

        landmarks = [_to_landmark(item) for item in results.pose_landmarks.landmark]

        # Reset filters if body wasn't detected in previous frame
        if not self._prev_detected:
            for i in range(len(landmarks)):
                for coord in ("x", "y", "z"):
                    key = (i, coord)
                    if key in self._filters:
                        self._filters[key].reset()

        # Apply smoothing
        if self._smooth_landmarks:
            dt = ctx.dt
            for i, lm in enumerate(landmarks):
                for coord in ("x", "y", "z"):
                    key = (i, coord)
                    if key not in self._filters:
                        self._filters[key] = OneEuroFilter(*self._filter_params)
                    val = getattr(lm, coord)
                    filtered_val = self._filters[key].filter(val, dt)
                    setattr(lm, coord, filtered_val)

        self._prev_detected = True
        return PoseResult(
            landmarks=landmarks,
            detected=True,
        )

    def close(self) -> None:
        """Release MediaPipe resources."""
        if self._pose is not None:
            self._pose.close()
            self._pose = None
            self._initialized = False
        self._prev_detected = False




def _to_landmark(item: Any) -> Landmark:
    return Landmark(
        x=float(item.x),
        y=float(item.y),
        z=float(item.z),
        visibility=float(getattr(item, "visibility", 1.0)),
    )
