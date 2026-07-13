"""Pure geometry helpers for vision and gestures."""

from __future__ import annotations

from math import acos, degrees, sqrt
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from animevision.gesture.base_gesture import GestureThresholds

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


def fingers_extended(hand: Any, thresholds: GestureThresholds | None = None) -> list[bool]:
    """Return rough per-finger extension flags for a hand result.

    Finger order: [thumb, index, middle, ring, pinky].

    Uses orientation-tolerant distance-ratio calculations for all fingers,
    and a palm/back-of-hand invariant dot-product check for the thumb.
    """
    landmarks = hand.landmarks
    if len(landmarks) < 21:
        return [False, False, False, False, False]

    # Get thresholds or use defaults
    if thresholds is not None:
        finger_ext_ratio = thresholds.finger_extension_ratio
    else:
        finger_ext_ratio = 0.82

    finger_flags = []
    # Index (5,6,8), Middle (9,10,12), Ring (13,14,16), Pinky (17,18,20)
    for mcp, pip, tip in [(5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20)]:
        d_mcp_pip = distance(landmarks[mcp], landmarks[pip])
        d_pip_tip = distance(landmarks[pip], landmarks[tip])
        d_mcp_tip = distance(landmarks[mcp], landmarks[tip])

        len_finger = d_mcp_pip + d_pip_tip
        ratio = d_mcp_tip / len_finger if len_finger > 0.0 else 0.0
        finger_flags.append(ratio >= finger_ext_ratio)

    handedness = getattr(hand, "handedness", "Unknown")
    thumb_extended = _thumb_extended(landmarks, handedness, thresholds)

    return [thumb_extended, *finger_flags]


def _thumb_extended(
    landmarks: list[Any], handedness: str, thresholds: GestureThresholds | None = None
) -> bool:
    """Return whether the thumb appears extended, accounting for hand side and orientation.

    Uses a rotation-invariant distance ratio check and a dot-product anatomical direction
    check relative to the Index-to-Pinky hand side vector.
    """
    if len(landmarks) < 5:
        return False

    if thresholds is not None:
        thumb_ext_ratio = thresholds.thumb_extension_ratio
        thumb_dir_tol = thresholds.thumb_direction_tolerance
    else:
        thumb_ext_ratio = 0.70
        thumb_dir_tol = -0.15

    # Thumb landmarks: CMC=2, MCP=3, TIP=4 (in tests / standard config)
    d_cmc_mcp = distance(landmarks[2], landmarks[3])
    d_mcp_tip = distance(landmarks[3], landmarks[4])
    d_cmc_tip = distance(landmarks[2], landmarks[4])

    len_thumb = d_cmc_mcp + d_mcp_tip
    ratio_thumb = d_cmc_tip / len_thumb if len_thumb > 0.0 else 0.0

    # Primary extension check: ratio
    thumb_ratio_ok = ratio_thumb >= thumb_ext_ratio

    # Secondary check: tip must be farther from base than MCP is
    tip_far = d_cmc_tip > d_cmc_mcp

    # Anatomical direction check: dot product with hand side vector S (from Pinky MCP 17 to Index MCP 5)
    s_x = landmarks[5].x - landmarks[17].x
    s_y = landmarks[5].y - landmarks[17].y
    s_len = sqrt(s_x**2 + s_y**2)

    if s_len > 0.01:
        # Normalize side vector
        s_nx = s_x / s_len
        s_ny = s_y / s_len

        # Thumb vector from MCP (3) to TIP (4)
        t_x = landmarks[4].x - landmarks[3].x
        t_y = landmarks[4].y - landmarks[3].y

        dot_radial = t_x * s_nx + t_y * s_ny
        direction_ok = dot_radial >= thumb_dir_tol
    else:
        # Fallback for synthetic tests where landmarks 5 and 17 overlap
        tip_x = landmarks[4].x
        mcp_x = landmarks[3].x
        if handedness == "Right":
            direction_ok = tip_x > mcp_x
        elif handedness == "Left":
            direction_ok = tip_x < mcp_x
        else:
            direction_ok = True

    return thumb_ratio_ok and tip_far and direction_ok


def thumb_points_up(hand: Any, min_vertical_delta: float) -> bool:
    """Return whether the thumb tip is clearly pointing upward."""
    landmarks = hand.landmarks
    if len(landmarks) < 21:
        return False
    above_wrist = float(landmarks[0].y) - float(landmarks[4].y) >= min_vertical_delta
    # Stricter: thumb tip must be above thumb MCP (3) and index MCP (5) to distinguish from fist
    above_knuckles = float(landmarks[4].y) < float(landmarks[3].y) and float(
        landmarks[4].y
    ) < float(landmarks[5].y)
    return above_wrist and above_knuckles


def _coords(point: Any) -> tuple[float, float, float]:
    if hasattr(point, "x") and hasattr(point, "y"):
        return float(point.x), float(point.y), float(getattr(point, "z", 0.0))
    if len(point) == 2:
        return float(point[0]), float(point[1]), 0.0
    return float(point[0]), float(point[1]), float(point[2])
