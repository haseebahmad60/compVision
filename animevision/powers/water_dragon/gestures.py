"""Pose and hand push classification for Water Dragon."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from animevision.gesture.conflict_policy import GestureClaim

if TYPE_CHECKING:
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["classify_water_dragon"]

_LEFT_SHOULDER = 11
_RIGHT_SHOULDER = 12
_LEFT_WRIST = 15
_RIGHT_WRIST = 16


def classify_water_dragon(
    hands: list[HandResult],
    pose: PoseResult | None,
    dt: float,
    prev_dist: float | None,
    cfg: dict[str, Any],
) -> tuple[GestureClaim | None, float, tuple[float, float] | None]:
    """Classify push gesture and return GestureClaim, current distance, and push direction.

    Args:
        hands: List of detected hands.
        pose: Pose result from the vision layer.
        dt: Elapsed frame time in seconds.
        prev_dist: Average hand-shoulder distance from the previous frame.
        cfg: Configuration settings dictionary.
    """
    if pose is None or not pose.detected or len(pose.landmarks) <= _RIGHT_WRIST:
        return None, 0.0, None

    detected_hands = [h for h in hands if h.detected]
    if len(detected_hands) < 2:
        return None, 0.0, None

    left_hand = next((h for h in detected_hands if h.handedness == "Left"), None)
    right_hand = next((h for h in detected_hands if h.handedness == "Right"), None)
    if left_hand is None or right_hand is None:
        return None, 0.0, None

    # Track landmarks
    ls = pose.landmarks[_LEFT_SHOULDER]
    rs = pose.landmarks[_RIGHT_SHOULDER]
    lw = pose.landmarks[_LEFT_WRIST]
    rw = pose.landmarks[_RIGHT_WRIST]

    # Shoulders midpoint
    smx = (ls.x + rs.x) * 0.5
    smy = (ls.y + rs.y) * 0.5

    # Wrists midpoint
    wmx = (lw.x + rw.x) * 0.5
    wmy = (lw.y + rw.y) * 0.5

    # Current distance from shoulder midpoint
    dist_l = math.hypot(lw.x - smx, lw.y - smy)
    dist_r = math.hypot(rw.x - smx, rw.y - smy)
    current_dist = (dist_l + dist_r) * 0.5

    # If no previous distance (first frame), just return current
    if prev_dist is None or dt <= 0.0:
        return None, current_dist, None

    # Calculate push speed (outward rate of change)
    speed = (current_dist - prev_dist) / dt
    speed_threshold = float(cfg.get("trigger_push_speed_threshold", 1.8))

    # Direction unit vector
    dx = wmx - smx
    dy = wmy - smy
    mag = math.hypot(dx, dy)
    direction = (dx / mag, dy / mag) if mag > 1e-6 else (1.0, 0.0)

    # Trigger cast if speed exceeds threshold and hands are extended past initial distance
    min_wrist_dist = float(cfg.get("trigger_wrist_shoulder_dist", 0.25))
    if speed >= speed_threshold and current_dist > min_wrist_dist:
        avg_visibility = (lw.visibility + rw.visibility) * 0.5
        confidence = avg_visibility * min(1.0, speed / (speed_threshold * 2.0))
        confidence = max(0.0, min(1.0, confidence))

        priority = int(cfg.get("priority", 2))
        exclusive_group = str(cfg.get("exclusive_group", "two_hand_cast"))
        cooldown_key = str(cfg.get("cooldown_key", "water_cast"))

        claim = GestureClaim(
            action="water_dragon",
            priority=priority,
            confidence=confidence,
            exclusive_group=exclusive_group,
            cooldown_key=cooldown_key,
        )
        return claim, current_dist, direction

    return None, current_dist, None
