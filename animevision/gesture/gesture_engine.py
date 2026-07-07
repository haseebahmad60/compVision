"""Pure gesture recognition from vision-layer hand dataclasses."""

from __future__ import annotations

from collections.abc import Sequence

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus, GestureDetectedEvent
from animevision.gesture.base_gesture import BaseGesture, GestureThresholds
from animevision.gesture.gesture_types import GestureResult, GestureType
from animevision.utils.geometry import fingers_extended, thumb_points_up
from animevision.vision.hands import HandResult

__all__ = ["GestureEngine"]


class _FlagGesture(BaseGesture):
    """Gesture classifier based on five finger-extension flags."""

    def __init__(
        self,
        gesture_type: GestureType,
        required: tuple[bool | None, bool | None, bool | None, bool | None, bool | None],
        require_thumb_up: bool = False,
    ) -> None:
        self.gesture_type = gesture_type
        self._required = required
        self._require_thumb_up = require_thumb_up

    def confidence(self, hand: HandResult, thresholds: GestureThresholds) -> float:
        """Return classifier confidence for ``hand`` from ``0.0`` to ``1.0``."""
        flags = fingers_extended(hand)
        if self._require_thumb_up and not thumb_points_up(hand, thresholds.thumb_up_min_vertical_delta):
            return 0.0
        scored = [
            expected == actual
            for expected, actual in zip(self._required, flags, strict=True)
            if expected is not None
        ]
        if not scored or not all(scored):
            return 0.0
        return 1.0


class GestureEngine:
    """Recognize configured M3 gestures and publish gesture events."""

    def __init__(self, config: ConfigManager, bus: EventBus | None = None) -> None:
        """Create the gesture engine.

        Args:
            config: Validated app config provider.
            bus: Optional EventBus used to publish ``GestureDetectedEvent``.
        """
        cfg = config.config.gestures
        self._thresholds = GestureThresholds(
            min_hand_confidence=cfg.min_hand_confidence,
            min_gesture_confidence=cfg.min_gesture_confidence,
            stability_frames=cfg.stability_frames,
            thumb_up_min_vertical_delta=cfg.thumb_up_min_vertical_delta,
        )
        self._bus = bus
        self._previous: dict[str, GestureType] = {}
        self._counts: dict[str, int] = {}
        self._gestures: Sequence[BaseGesture] = (
            _FlagGesture(GestureType.OPEN_PALM, (True, True, True, True, True)),
            _FlagGesture(GestureType.CLOSED_FIST, (False, False, False, False, False)),
            _FlagGesture(GestureType.PEACE_SIGN, (None, True, True, False, False)),
            _FlagGesture(GestureType.POINT, (None, True, False, False, False)),
            _FlagGesture(GestureType.THUMBS_UP, (True, None, False, False, False), True),
        )

    def evaluate(self, hands: list[HandResult]) -> list[GestureResult]:
        """Return one gesture result per detected hand and publish events."""
        results = [self._evaluate_hand(hand) for hand in hands if hand.detected]
        for result in results:
            if self._bus is not None:
                self._bus.publish(
                    GestureDetectedEvent(
                        handedness=result.handedness,
                        gesture=result.gesture.value,
                        confidence=result.confidence,
                        stable=result.stable,
                        frame_count=result.frame_count,
                    )
                )
        return results

    def _evaluate_hand(self, hand: HandResult) -> GestureResult:
        gesture, confidence = self._classify(hand)
        key = hand.handedness
        previous = self._previous.get(key)
        frame_count = self._counts.get(key, 0) + 1 if previous is gesture else 1
        self._previous[key] = gesture
        self._counts[key] = frame_count
        return GestureResult(
            handedness=hand.handedness,
            gesture=gesture,
            confidence=confidence,
            stable=frame_count >= self._thresholds.stability_frames,
            frame_count=frame_count,
            hand_confidence=hand.confidence,
        )

    def _classify(self, hand: HandResult) -> tuple[GestureType, float]:
        if len(hand.landmarks) < 21 or hand.confidence < self._thresholds.min_hand_confidence:
            return GestureType.UNKNOWN, 0.0

        best_type = GestureType.UNKNOWN
        best_confidence = 0.0
        for gesture in self._gestures:
            confidence = gesture.confidence(hand, self._thresholds) * hand.confidence
            if confidence > best_confidence:
                best_type = gesture.gesture_type
                best_confidence = confidence

        if best_confidence < self._thresholds.min_gesture_confidence:
            return GestureType.UNKNOWN, best_confidence
        return best_type, min(best_confidence, 1.0)
