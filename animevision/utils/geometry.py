"""Pure geometry helpers for vision and gestures."""

from __future__ import annotations

from math import acos, degrees, sqrt
from typing import Any

__all__ = [
    "angle_between",
    "distance",
    "fingers_extended",
    "landmark_to_pixel",
    "thumb_points_up",
]

_FINGER_TIPS = (4, 8, 12, 16, 20)
_FINGER_PIPS = (3, 6, 10, 14, 18)


def landmark_to_pixel(lm: Any, width: int, height: int) -> tuple[int, int]:
    """Convert a normalized landmark to clamped pixel coordinates."""
    x = min(max(float(lm.x), 0.0), 1.0)
    y = min(max(float(lm.y), 0.0), 1.0)
    return min(width - 1, round(x * (width - 1))), min(height - 1, round(y * (height - 1)))


def distance(a: Any, b: Any) -> float:
    """Return Euclidean distance between two 2D or 3D point-like objects."""
    ax, ay, az = _coords(a)
    bx, by, bz = _coords(b)
    return sqrt((ax - bx) ** 2 + (ay - by) ** 2 + (az - bz) ** 2)


def angle_between(a: Any, b: Any, c: Any) -> float:
    """Return the angle in degrees at point ``b`` for ``a-b-c``."""
    ax, ay, az = _coords(a)
    bx, by, bz = _coords(b)
    cx, cy, cz = _coords(c)
    ba = (ax - bx, ay - by, az - bz)
    bc = (cx - bx, cy - by, cz - bz)
    ba_len = sqrt(sum(component * component for component in ba))
    bc_len = sqrt(sum(component * component for component in bc))
    if ba_len == 0.0 or bc_len == 0.0:
        return 0.0
    cosine = sum(left * right for left, right in zip(ba, bc, strict=True)) / (ba_len * bc_len)
    return degrees(acos(min(max(cosine, -1.0), 1.0)))


def fingers_extended(hand: Any) -> list[bool]:
    """Return rough per-finger extension flags for a hand result.

    This is a pure geometry helper, not gesture recognition. M3 consumes these
    booleans to classify gestures.
    """
    landmarks = hand.landmarks
    if len(landmarks) < 21:
        return [False, False, False, False, False]
    return [
        abs(landmarks[4].x - landmarks[2].x) > abs(landmarks[3].x - landmarks[2].x),
        *[landmarks[tip].y < landmarks[pip].y for tip, pip in zip(_FINGER_TIPS[1:], _FINGER_PIPS[1:], strict=True)],
    ]


def thumb_points_up(hand: Any, min_vertical_delta: float) -> bool:
    """Return whether the thumb tip is clearly above the wrist."""
    landmarks = hand.landmarks
    if len(landmarks) < 21:
        return False
    return float(landmarks[0].y) - float(landmarks[4].y) >= min_vertical_delta


def _coords(point: Any) -> tuple[float, float, float]:
    if hasattr(point, "x") and hasattr(point, "y"):
        return float(point.x), float(point.y), float(getattr(point, "z", 0.0))
    if len(point) == 2:
        return float(point[0]), float(point[1]), 0.0
    return float(point[0]), float(point[1]), float(point[2])
