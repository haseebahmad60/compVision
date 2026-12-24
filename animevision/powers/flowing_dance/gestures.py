"""Hand trajectory tracking classification and gesture claim construction for Flowing Dance."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from animevision.gesture.conflict_policy import GestureClaim

if TYPE_CHECKING:
    from animevision.vision.hands import HandResult

__all__ = ["classify_flowing_dance"]


def classify_flowing_dance(
    hands: list[HandResult],
    cfg: dict[str, Any],
) -> GestureClaim | None:
    """Classify flowing dance and return a GestureClaim with dynamic confidence.

    Args:
        hands: List of detected hands.
        cfg: Configuration settings dictionary.
    """
    detected_hands = [h for h in hands if h.detected]
    if not detected_hands:
        return None

    # Pick the hand with the highest confidence
    best_hand = max(detected_hands, key=lambda h: h.confidence)
    min_conf = float(cfg.get("trigger_min_hand_confidence", 0.50))

    if best_hand.confidence < min_conf:
        return None

    priority = int(cfg.get("priority", 2))
    exclusive_group = str(cfg.get("exclusive_group", "hand_cast"))
    cooldown_key = str(cfg.get("cooldown_key", "water_cast"))

    return GestureClaim(
        action="flowing_dance",
        priority=priority,
        confidence=best_hand.confidence,
        exclusive_group=exclusive_group,
        cooldown_key=cooldown_key,
    )
