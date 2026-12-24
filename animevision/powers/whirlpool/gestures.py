"""Two-hand rotation classification and gesture claim construction for Whirlpool."""

from __future__ import annotations

import math
from collections import deque
from typing import TYPE_CHECKING, Any

from animevision.gesture.conflict_policy import GestureClaim

if TYPE_CHECKING:
    from animevision.vision.hands import HandResult

__all__ = ["classify_whirlpool"]


def classify_whirlpool(
    hands: list[HandResult],
    cfg: dict[str, Any],
    history: deque[float],
) -> GestureClaim | None:
    """Classify two-hand rotation and return a GestureClaim with dynamic confidence.

    Args:
        hands: List of detected hands.
        cfg: Configuration settings dictionary.
        history: Rolling deque storing angle history (modified in place).
    """
    detected_hands = [h for h in hands if h.detected]
    if len(detected_hands) < 2:
        history.clear()
        return None

    # Get left and right hands
    left_hand = next((h for h in detected_hands if h.handedness == "Left"), None)
    right_hand = next((h for h in detected_hands if h.handedness == "Right"), None)

    if left_hand is None or right_hand is None:
        history.clear()
        return None

    # Verify tracking confidence
    min_conf = float(cfg.get("trigger_min_hand_confidence", 0.50))
    if left_hand.confidence < min_conf or right_hand.confidence < min_conf:
        history.clear()
        return None

    # Calculate wrist center or knuckles midpoint vector
    # Wrist is landmark 0, index MCP is landmark 5
    w_left = left_hand.landmarks[0]
    w_right = right_hand.landmarks[0]

    dx = w_right.x - w_left.x
    dy = w_right.y - w_left.y
    angle = math.atan2(dy, dx)

    # Maintain sliding window history
    history.append(angle)

    # Calculate cumulative angular change
    cumulative_change = 0.0
    for i in range(1, len(history)):
        diff = history[i] - history[i - 1]
        # Resolve wrap-around
        diff = (diff + math.pi) % (2.0 * math.pi) - math.pi
        cumulative_change += abs(diff)

    threshold = float(cfg.get("trigger_rotation_threshold", 4.71))
    if cumulative_change < threshold:
        return None

    # Dynamic confidence based on completeness of rotation and hand visibility
    avg_visibility = (left_hand.confidence + right_hand.confidence) * 0.5
    confidence = avg_visibility * min(1.0, cumulative_change / (2.0 * math.pi))
    confidence = max(0.0, min(1.0, confidence))

    priority = int(cfg.get("priority", 2))
    exclusive_group = str(cfg.get("exclusive_group", "two_hand_cast"))
    cooldown_key = str(cfg.get("cooldown_key", "water_cast"))

    return GestureClaim(
        action="whirlpool",
        priority=priority,
        confidence=confidence,
        exclusive_group=exclusive_group,
        cooldown_key=cooldown_key,
    )
