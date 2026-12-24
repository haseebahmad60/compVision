"""Gesture value objects exposed by the interpretation layer."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

__all__ = ["GestureResult", "GestureType"]


class GestureType(Enum):
    """Supported M3 hand gestures."""

    UNKNOWN = "unknown"
    OPEN_PALM = "open_palm"
    CLOSED_FIST = "closed_fist"
    POINT = "point"
    PEACE_SIGN = "peace_sign"
    THUMBS_UP = "thumbs_up"

    @property
    def label(self) -> str:
        """Return a compact display label."""
        if self is GestureType.CLOSED_FIST:
            return "Closed Fist (experimental)"
        return self.value.replace("_", " ").title()


@dataclass(frozen=True)
class GestureResult:
    """Recognition result for one detected hand.

    Attributes:
        handedness: Hand label from the vision layer.
        gesture: Recognized gesture type.
        confidence: Gesture confidence from ``0.0`` to ``1.0``.
        stable: True once the same gesture has persisted long enough.
        frame_count: Number of consecutive frames for this gesture on this hand.
        hand_confidence: Detection confidence reported by the hand tracker.
    """

    handedness: str
    gesture: GestureType
    confidence: float
    stable: bool
    frame_count: int
    hand_confidence: float
