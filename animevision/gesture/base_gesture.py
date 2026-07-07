"""Base contracts for pure hand-gesture classifiers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from animevision.gesture.gesture_types import GestureType
from animevision.vision.hands import HandResult

__all__ = ["BaseGesture", "GestureThresholds"]


@dataclass(frozen=True)
class GestureThresholds:
    """Configurable gesture-recognition thresholds."""

    min_hand_confidence: float = 0.45
    min_gesture_confidence: float = 0.7
    stability_frames: int = 3
    thumb_up_min_vertical_delta: float = 0.06


class BaseGesture(ABC):
    """Abstract base class for M3 gesture classifiers."""

    gesture_type: GestureType

    @abstractmethod
    def confidence(self, hand: HandResult, thresholds: GestureThresholds) -> float:
        """Return classifier confidence for ``hand`` from ``0.0`` to ``1.0``."""
