"""Tests for gesture base contracts."""

from __future__ import annotations

from animevision.gesture.base_gesture import BaseGesture, GestureThresholds
from animevision.gesture.gesture_types import GestureType
from animevision.vision.hands import HandResult


def test_gesture_threshold_defaults_are_m3_safe() -> None:
    """Default thresholds define confidence and stability gates."""
    thresholds = GestureThresholds()

    assert thresholds.min_hand_confidence > 0.0
    assert thresholds.min_gesture_confidence > 0.0
    assert thresholds.stability_frames >= 1


def test_base_gesture_subclass_exposes_confidence() -> None:
    """Subclasses implement a confidence classifier."""

    class AlwaysGesture(BaseGesture):
        gesture_type = GestureType.OPEN_PALM

        def confidence(self, hand: HandResult, thresholds: GestureThresholds) -> float:
            return 1.0

    gesture = AlwaysGesture()

    assert gesture.gesture_type is GestureType.OPEN_PALM
