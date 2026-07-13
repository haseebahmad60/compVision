"""State values for the two-hand Kamehameha interaction."""

from __future__ import annotations

import math
from enum import Enum
from typing import TYPE_CHECKING

from animevision.utils.geometry import landmark_to_pixel

if TYPE_CHECKING:
    from animevision.vision.hands import HandResult

__all__ = ["KamehamehaState", "extract_palms", "palm_distance"]

_PALM_LANDMARK = 9


class KamehamehaState(Enum):
    """Lifecycle states for charging and firing the power."""

    IDLE = "idle"
    CHARGING = "charging"
    FIRING = "firing"
    RECOVER = "recover"


def extract_palms(
    hands: list[HandResult], frame_size: tuple[int, int]
) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """Return the first two valid palm pixels from tracker-neutral hand data."""
    detected = [hand for hand in hands if hand.detected and len(hand.landmarks) > _PALM_LANDMARK]
    if len(detected) < 2:
        return None
    palms = [
        landmark_to_pixel(hand.landmarks[_PALM_LANDMARK], *frame_size)
        for hand in detected[:2]
    ]
    return palms[0], palms[1]


def palm_distance(palms: tuple[tuple[int, int], tuple[int, int]]) -> float:
    """Return Euclidean distance between two palm pixels."""
    return math.dist(palms[0], palms[1])
