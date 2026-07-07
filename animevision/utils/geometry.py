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

    Finger order: [thumb, index, middle, ring, pinky].

    For the thumb we use an x-axis heuristic that is handedness-aware:
    a Right hand's extended thumb tip moves to *higher* x (toward the right
    lateral side in selfie view), a Left hand's to *lower* x.  We fall back
    to the absolute-distance heuristic when handedness is unknown so the
    function stays useful in unit tests that pass synthetic hands without a
    ``handedness`` attribute.

    This is a pure geometry helper, not gesture recognition. M3 consumes these
    booleans to classify gestures.
    """
    landmarks = hand.landmarks
    if len(landmarks) < 21:
        return [False, False, False, False, False]

    handedness = getattr(hand, "handedness", "Unknown")
    thumb_extended = _thumb_extended(landmarks, handedness)

    return [
        thumb_extended,
        *[landmarks[tip].y < landmarks[pip].y for tip, pip in zip(_FINGER_TIPS[1:], _FINGER_PIPS[1:], strict=True)],
    ]


def _thumb_extended(landmarks: list[Any], handedness: str) -> bool:
    """Return whether the thumb appears extended, accounting for hand side.

    In the selfie-mirror view (``mirror=True`` in FramePipeline) the camera
    image is flipped so your right hand appears on the right side of the
    screen.  MediaPipe processes the flipped image, so its x axis increases
    left→right in the *already mirrored* frame.

    Convention after mirroring:
    - Right hand: extended thumb tip has *higher* x than the MCP joint
      (thumb extends toward the right/lateral side in selfie view).
    - Left  hand: extended thumb tip has *lower*  x than the MCP joint
      (thumb extends toward the left/lateral side in selfie view).

    We also require the tip to be farther from the CMC (landmark 2) than the
    MCP (landmark 3) is, as a secondary sanity check.
    """
    tip_x = landmarks[4].x
    mcp_x = landmarks[3].x
    cmc_x = landmarks[2].x

    # Secondary check: tip must be farther from the base than MCP is.
    tip_far = abs(tip_x - cmc_x) > abs(mcp_x - cmc_x)

    if handedness == "Right":
        # Thumb opens towards higher x on a right hand in selfie-mirror view.
        return tip_x > mcp_x and tip_far
    if handedness == "Left":
        # Thumb opens towards lower x on a left hand in selfie-mirror view.
        return tip_x < mcp_x and tip_far
    # Unknown handedness: fall back to distance-only check (keeps tests working).
    return tip_far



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
