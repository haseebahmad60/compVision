"""Pose classification and gesture claim construction for Water Wheel."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from animevision.gesture.conflict_policy import GestureClaim

if TYPE_CHECKING:
    from animevision.vision.pose import PoseResult

__all__ = ["classify_water_wheel"]

_LEFT_SHOULDER = 11
_RIGHT_SHOULDER = 12
_LEFT_ELBOW = 13
_RIGHT_ELBOW = 14
_LEFT_WRIST = 15
_RIGHT_WRIST = 16
_LEFT_HIP = 23
_RIGHT_HIP = 24


def classify_water_wheel(pose: PoseResult | None, cfg: dict[str, Any]) -> GestureClaim | None:
    """Classify user pose and return a GestureClaim with dynamic confidence.

    Args:
        pose: Pose result from the vision layer.
        cfg: Configuration settings dictionary.
    """
    if pose is None or not pose.detected or len(pose.landmarks) <= _RIGHT_HIP:
        return None

    # Required landmarks for verification
    indices = [
        _LEFT_SHOULDER,
        _RIGHT_SHOULDER,
        _LEFT_ELBOW,
        _RIGHT_ELBOW,
        _LEFT_WRIST,
        _RIGHT_WRIST,
        _LEFT_HIP,
        _RIGHT_HIP,
    ]
    landmarks = [pose.landmarks[idx] for idx in indices]

    # Calculate average visibility
    avg_visibility = sum(lm.visibility for lm in landmarks) / len(landmarks)
    if avg_visibility < 0.45:
        return None

    # Extract coordinates
    ls = pose.landmarks[_LEFT_SHOULDER]
    rs = pose.landmarks[_RIGHT_SHOULDER]
    le = pose.landmarks[_LEFT_ELBOW]
    re = pose.landmarks[_RIGHT_ELBOW]
    lw = pose.landmarks[_LEFT_WRIST]
    rw = pose.landmarks[_RIGHT_WRIST]
    lh = pose.landmarks[_LEFT_HIP]
    rh = pose.landmarks[_RIGHT_HIP]

    # 1. Waist Level Check
    waist_y = (lh.y + rh.y) * 0.5
    wrist_y = (lw.y + rw.y) * 0.5
    wrist_dist = abs(wrist_y - waist_y)
    max_wrist_dist = float(cfg.get("trigger_wrist_hip_dist", 0.15))

    if wrist_dist > max_wrist_dist:
        return None
    # Normalized error ratio (0.0 = perfect waist alignment, 1.0 = boundary)
    wrist_err = wrist_dist / max_wrist_dist

    # 2. Elbow Flare Check (elbow distance vs shoulder distance)
    shoulder_span = math.hypot(ls.x - rs.x, ls.y - rs.y)
    elbow_span = math.hypot(le.x - re.x, le.y - re.y)
    if shoulder_span < 1e-6:
        return None

    elbow_ratio = elbow_span / shoulder_span
    min_flare_ratio = float(cfg.get("trigger_elbow_flare_ratio", 1.15))

    if elbow_ratio < min_flare_ratio:
        return None

    # Calculate flare score (1.0 = well flared, scaling down towards threshold)
    flare_score = min(1.0, elbow_ratio / (min_flare_ratio * 1.4))

    # 3. Dynamic Confidence Calculation
    # Combine visibility, wrist alignment, and flare completeness
    confidence = avg_visibility * (1.0 - wrist_err * 0.4) * (0.6 + 0.4 * flare_score)
    confidence = max(0.0, min(1.0, confidence))

    # Retrieve conflict parameters from YAML config
    priority = int(cfg.get("priority", 2))
    exclusive_group = str(cfg.get("exclusive_group", "body_cast"))
    cooldown_key = str(cfg.get("cooldown_key", "water_cast"))

    return GestureClaim(
        action="water_wheel",
        priority=priority,
        confidence=confidence,
        exclusive_group=exclusive_group,
        cooldown_key=cooldown_key,
    )
