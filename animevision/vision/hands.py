"""MediaPipe Hands adapter."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from animevision.core.frame_pipeline import FrameContext
from animevision.utils.filters import OneEuroFilter
from animevision.utils.geometry import landmark_to_pixel
from animevision.utils.logger import get_logger
from animevision.vision.base_tracker import BaseTracker, Landmark

__all__ = ["HandResult", "HandTracker"]

_WRIST_INDEX = 0
logger = get_logger(__name__)


@dataclass
class HandResult:
    """Detected hand data independent of MediaPipe types."""

    landmarks: list[Landmark]
    handedness: str
    wrist_pixel: tuple[int, int]
    confidence: float
    detected: bool
    velocity_pixel: tuple[float, float] = (0.0, 0.0)


class HandTracker(BaseTracker[list[HandResult]]):
    """Track zero, one, or two hands from an RGB frame."""

    def __init__(
        self,
        max_num_hands: int = 2,
        min_detection_conf: float = 0.6,
        min_tracking_conf: float = 0.5,
        model_complexity: int = 1,
        smooth_landmarks: bool = True,
        one_euro_mincutoff: float = 0.65,
        one_euro_beta: float = 0.035,
        one_euro_dcutoff: float = 1.2,
    ) -> None:
        """Create a MediaPipe Hands tracker."""
        os.environ.setdefault("MPLCONFIGDIR", str(Path("data/matplotlib").resolve()))
        import mediapipe as mp

        if not hasattr(mp, "solutions"):
            logger.warning("MediaPipe solutions API is unavailable; hand tracking disabled")
            self._hands = None
            return

        hands_module = mp.solutions.hands
        self._hands = hands_module.Hands(
            static_image_mode=False,
            max_num_hands=max_num_hands,
            model_complexity=model_complexity,
            min_detection_confidence=min_detection_conf,
            min_tracking_confidence=min_tracking_conf,
        )

        self._smooth_landmarks = smooth_landmarks
        self._filter_params = (one_euro_mincutoff, one_euro_beta, one_euro_dcutoff)
        self._filters: dict[tuple[str, int, str], OneEuroFilter] = {}
        self._prev_detected_handedness: set[str] = set()
        self._prev_wrist_pixels: dict[str, tuple[int, int]] = {}

    def update(self, ctx: FrameContext) -> list[HandResult]:
        """Return all detected hands for ``ctx``."""
        if self._hands is None:
            return []
        ctx.image_rgb.flags.writeable = False
        try:
            results = self._hands.process(ctx.image_rgb)
        finally:
            ctx.image_rgb.flags.writeable = True

        if not results.multi_hand_landmarks:
            self._prev_detected_handedness.clear()
            return []

        height, width = ctx.image_rgb.shape[:2]
        handedness_items = results.multi_handedness or []
        hands: list[HandResult] = []
        current_handedness: set[str] = set()

        for index, hand_landmarks in enumerate(results.multi_hand_landmarks):
            landmarks = [_to_landmark(item) for item in hand_landmarks.landmark]
            handedness, confidence = _handedness(handedness_items, index)
            current_handedness.add(handedness)

            # If the hand wasn't detected in the previous frame, reset its filters to prevent jumps
            if handedness not in self._prev_detected_handedness:
                for i in range(len(landmarks)):
                    for coord in ("x", "y", "z"):
                        key = (handedness, i, coord)
                        if key in self._filters:
                            self._filters[key].reset()
                self._prev_wrist_pixels.pop(handedness, None)

            # Apply smoothing if enabled
            if self._smooth_landmarks:
                dt = ctx.dt
                for i, lm in enumerate(landmarks):
                    for coord in ("x", "y", "z"):
                        key = (handedness, i, coord)
                        if key not in self._filters:
                            self._filters[key] = OneEuroFilter(*self._filter_params)
                        val = getattr(lm, coord)
                        filtered_val = self._filters[key].filter(val, dt)
                        setattr(lm, coord, filtered_val)

            wrist_pixel = landmark_to_pixel(landmarks[_WRIST_INDEX], width, height)
            prev_wrist = self._prev_wrist_pixels.get(handedness)
            if prev_wrist is not None and ctx.dt > 0.0:
                velocity_pixel = (
                    (wrist_pixel[0] - prev_wrist[0]) / ctx.dt,
                    (wrist_pixel[1] - prev_wrist[1]) / ctx.dt,
                )
            else:
                velocity_pixel = (0.0, 0.0)
            self._prev_wrist_pixels[handedness] = wrist_pixel

            hands.append(
                HandResult(
                    landmarks=landmarks,
                    handedness=handedness,
                    wrist_pixel=wrist_pixel,
                    confidence=confidence,
                    detected=True,
                    velocity_pixel=velocity_pixel,
                )
            )

        self._prev_detected_handedness = current_handedness
        for handedness in set(self._prev_wrist_pixels) - current_handedness:
            self._prev_wrist_pixels.pop(handedness, None)
        return hands

    def close(self) -> None:
        """Release MediaPipe resources."""
        if self._hands is not None:
            self._hands.close()


def _to_landmark(item: Any) -> Landmark:
    return Landmark(
        x=float(item.x),
        y=float(item.y),
        z=float(item.z),
        visibility=float(getattr(item, "visibility", 1.0)),
    )


def _handedness(items: list[Any], index: int) -> tuple[str, float]:
    if index >= len(items) or not items[index].classification:
        return "Unknown", 0.0
    classification = items[index].classification[0]
    return str(classification.label), float(classification.score)
