"""Pure gesture recognition from vision-layer hand dataclasses."""

from __future__ import annotations

from collections import Counter, deque
from collections.abc import Sequence

from animevision.core.config_manager import ConfigManager
from animevision.core.events import (
    EventBus,
    GestureActiveEvent,
    GestureDetectedEvent,
    GestureEndedEvent,
    GestureStartedEvent,
)
from animevision.gesture.base_gesture import BaseGesture, GestureThresholds
from animevision.gesture.gesture_types import GestureResult, GestureType
from animevision.utils.geometry import fingers_extended, thumb_points_up
from animevision.vision.hands import HandResult

__all__ = ["GestureEngine"]


class _OpenPalmGesture(BaseGesture):
    """Classifier for OPEN_PALM: all 5 fingers extended."""

    @property
    def gesture_type(self) -> GestureType:
        return GestureType.OPEN_PALM

    def confidence(self, hand: HandResult, thresholds: GestureThresholds) -> float:
        flags = fingers_extended(hand, thresholds)
        if all(flags):
            return 1.0
        return 0.0


class _ThumbsUpGesture(BaseGesture):
    """Classifier for THUMBS_UP: thumb extended and points up, other fingers curled."""

    @property
    def gesture_type(self) -> GestureType:
        return GestureType.THUMBS_UP

    def confidence(self, hand: HandResult, thresholds: GestureThresholds) -> float:
        flags = fingers_extended(hand, thresholds)
        if flags[0] is True and not any(flags[1:]):
            if thumb_points_up(hand, thresholds.thumb_up_min_vertical_delta):
                return 1.0
        return 0.0


class _PointGesture(BaseGesture):
    """Classifier for POINT: index finger extended, others curled, thumb ignored."""

    @property
    def gesture_type(self) -> GestureType:
        return GestureType.POINT

    def confidence(self, hand: HandResult, thresholds: GestureThresholds) -> float:
        flags = fingers_extended(hand, thresholds)
        if flags[1] is True and not any(flags[2:]):
            return 1.0
        return 0.0


class _PeaceSignGesture(BaseGesture):
    """Classifier for PEACE_SIGN: index and middle extended, ring/pinky curled, thumb ignored."""

    @property
    def gesture_type(self) -> GestureType:
        return GestureType.PEACE_SIGN

    def confidence(self, hand: HandResult, thresholds: GestureThresholds) -> float:
        flags = fingers_extended(hand, thresholds)
        if flags[1] is True and flags[2] is True and not flags[3] and not flags[4]:
            return 1.0
        return 0.0


class _ClosedFistGesture(BaseGesture):
    """Classifier for CLOSED_FIST: four non-thumb fingers curled.

    Explicitly rejects if thumb is extended or points up.
    """

    @property
    def gesture_type(self) -> GestureType:
        return GestureType.CLOSED_FIST

    def confidence(self, hand: HandResult, thresholds: GestureThresholds) -> float:
        if not thresholds.enable_closed_fist:
            return 0.0
        flags = fingers_extended(hand, thresholds)
        if any(flags[1:]):
            return 0.0
        if flags[0] is True:
            return 0.0
        if thumb_points_up(hand, thresholds.thumb_up_min_vertical_delta):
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
            finger_extension_ratio=cfg.finger_extension_ratio,
            thumb_extension_ratio=cfg.thumb_extension_ratio,
            thumb_direction_tolerance=cfg.thumb_direction_tolerance,
            debounce_window=cfg.debounce_window,
            enable_closed_fist=cfg.enable_closed_fist,
        )

        self._bus = bus
        self._previous: dict[str, GestureType] = {}
        self._counts: dict[str, int] = {}
        self._history: dict[str, deque[tuple[GestureType, float]]] = {}
        self._active_stable_gesture: dict[str, GestureType] = {}

        self._gestures: Sequence[BaseGesture] = (
            _OpenPalmGesture(),
            _ThumbsUpGesture(),
            _PointGesture(),
            _PeaceSignGesture(),
            _ClosedFistGesture(),
        )

    def evaluate(self, hands: list[HandResult]) -> list[GestureResult]:
        """Return one gesture result per detected hand and publish events."""
        detected_keys = {hand.handedness for hand in hands if hand.detected}
        tracked_keys = (
            set(self._history.keys())
            | set(self._active_stable_gesture.keys())
            | set(self._previous.keys())
        )
        for key in tracked_keys:
            if key not in detected_keys:
                self._history.pop(key, None)
                self._previous.pop(key, None)
                self._counts.pop(key, None)
                prev_stable = self._active_stable_gesture.pop(key, GestureType.UNKNOWN)
                if prev_stable is not GestureType.UNKNOWN and self._bus is not None:
                    self._bus.publish(GestureEndedEvent(handedness=key, gesture=prev_stable))

        results = [self._evaluate_hand(hand) for hand in hands if hand.detected]
        for result in results:
            key = result.handedness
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

                # Transition tracking for stable gestures
                current_stable_gesture = (
                    result.gesture
                    if (result.stable and result.gesture is not GestureType.UNKNOWN)
                    else GestureType.UNKNOWN
                )
                prev_stable = self._active_stable_gesture.get(key, GestureType.UNKNOWN)
                if current_stable_gesture is not prev_stable:
                    if prev_stable is not GestureType.UNKNOWN:
                        self._bus.publish(GestureEndedEvent(handedness=key, gesture=prev_stable))
                    if current_stable_gesture is not GestureType.UNKNOWN:
                        self._bus.publish(
                            GestureStartedEvent(handedness=key, gesture=current_stable_gesture)
                        )
                    self._active_stable_gesture[key] = current_stable_gesture
                elif current_stable_gesture is not GestureType.UNKNOWN:
                    self._bus.publish(
                        GestureActiveEvent(handedness=key, gesture=current_stable_gesture)
                    )
        return results

    def _evaluate_hand(self, hand: HandResult) -> GestureResult:
        raw_gesture, raw_confidence = self._classify(hand)
        key = hand.handedness
        window_size = self._thresholds.debounce_window

        if window_size <= 1:
            # Match current raw M3 behavior (no debounce)
            gesture = raw_gesture
            confidence = raw_confidence
        else:
            if key not in self._history:
                self._history[key] = deque(maxlen=window_size)
            self._history[key].append((raw_gesture, raw_confidence))

            # Majority voting (mode) over the debounce window
            counts = Counter(g for g, _ in self._history[key])
            most_common_gesture, vote_count = counts.most_common(1)[0]

            # Require strict majority (more than 50% of the window)
            required_votes = len(self._history[key]) // 2 + 1

            if vote_count >= required_votes:
                gesture = most_common_gesture
                matching_confidences = [c for g, c in self._history[key] if g == gesture]
                confidence = (
                    sum(matching_confidences) / len(matching_confidences)
                    if matching_confidences
                    else 0.0
                )
            else:
                gesture = GestureType.UNKNOWN
                confidence = 0.0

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

        for gesture in self._gestures:
            confidence = gesture.confidence(hand, self._thresholds) * hand.confidence
            if confidence >= self._thresholds.min_gesture_confidence:
                return gesture.gesture_type, min(confidence, 1.0)

        return GestureType.UNKNOWN, 0.0
