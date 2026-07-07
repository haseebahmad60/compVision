"""Tests for the M3 gesture engine."""

from __future__ import annotations

from types import SimpleNamespace

from animevision.core.events import EventBus, GestureDetectedEvent
from animevision.gesture.gesture_engine import GestureEngine
from animevision.gesture.gesture_types import GestureType
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult


def test_open_palm_is_recognized() -> None:
    """Five extended fingers produce OPEN_PALM."""
    result = _engine().evaluate([_hand([True, True, True, True, True])])[0]

    assert result.gesture is GestureType.OPEN_PALM


def test_closed_fist_is_recognized() -> None:
    """Five curled fingers produce CLOSED_FIST."""
    result = _engine().evaluate([_hand([False, False, False, False, False])])[0]

    assert result.gesture is GestureType.CLOSED_FIST


def test_point_is_recognized() -> None:
    """Only index extended produces POINT."""
    result = _engine().evaluate([_hand([False, True, False, False, False])])[0]

    assert result.gesture is GestureType.POINT


def test_peace_sign_is_recognized() -> None:
    """Index and middle extended produce PEACE_SIGN."""
    result = _engine().evaluate([_hand([False, True, True, False, False])])[0]

    assert result.gesture is GestureType.PEACE_SIGN


def test_thumbs_up_is_recognized() -> None:
    """A raised thumb with other fingers curled produces THUMBS_UP."""
    result = _engine().evaluate([_hand([True, False, False, False, False], thumb_up=True)])[0]

    assert result.gesture is GestureType.THUMBS_UP


def test_low_hand_confidence_returns_unknown() -> None:
    """Hands below the configured confidence gate are ignored."""
    result = _engine().evaluate([_hand([True, True, True, True, True], confidence=0.3)])[0]

    assert result.gesture is GestureType.UNKNOWN
    assert result.confidence == 0.0


def test_invalid_landmarks_return_unknown() -> None:
    """A malformed hand result does not raise."""
    hand = HandResult(
        landmarks=[],
        handedness="Right",
        wrist_pixel=(0, 0),
        confidence=0.95,
        detected=True,
    )

    result = _engine().evaluate([hand])[0]

    assert result.gesture is GestureType.UNKNOWN


def test_two_hands_are_evaluated_independently() -> None:
    """Each hand receives its own gesture result."""
    results = _engine().evaluate(
        [
            _hand([True, True, True, True, True], handedness="Left"),
            _hand([False, False, False, False, False], handedness="Right"),
        ]
    )

    assert [result.handedness for result in results] == ["Left", "Right"]
    assert [result.gesture for result in results] == [
        GestureType.OPEN_PALM,
        GestureType.CLOSED_FIST,
    ]


def test_stability_counts_consecutive_frames_per_hand() -> None:
    """Stable turns true after the configured consecutive frame count."""
    engine = _engine(stability_frames=2)
    hand = _hand([False, True, False, False, False])

    first = engine.evaluate([hand])[0]
    second = engine.evaluate([hand])[0]

    assert first.stable is False
    assert first.frame_count == 1
    assert second.stable is True
    assert second.frame_count == 2


def test_gesture_events_are_published() -> None:
    """GestureEngine publishes one event for each gesture result."""
    bus = EventBus()
    received: list[GestureDetectedEvent] = []
    bus.subscribe(GestureDetectedEvent, lambda event: received.append(event))

    _engine(bus=bus).evaluate([_hand([False, True, True, False, False])])

    assert len(received) == 1
    assert received[0].gesture == GestureType.PEACE_SIGN.value
    assert received[0].handedness == "Right"


def _engine(
    *,
    bus: EventBus | None = None,
    min_hand_confidence: float = 0.45,
    min_gesture_confidence: float = 0.7,
    stability_frames: int = 3,
) -> GestureEngine:
    cfg = SimpleNamespace(
        min_hand_confidence=min_hand_confidence,
        min_gesture_confidence=min_gesture_confidence,
        stability_frames=stability_frames,
        thumb_up_min_vertical_delta=0.06,
    )
    return GestureEngine(SimpleNamespace(config=SimpleNamespace(gestures=cfg)), bus)


def _hand(
    flags: list[bool],
    *,
    handedness: str = "Right",
    confidence: float = 0.95,
    thumb_up: bool = False,
) -> HandResult:
    landmarks = [Landmark(x=0.5, y=0.8, z=0.0) for _ in range(21)]
    _set_thumb(landmarks, flags[0], thumb_up)
    for extended, tip, pip in zip(flags[1:], [8, 12, 16, 20], [6, 10, 14, 18], strict=True):
        landmarks[pip].y = 0.5
        landmarks[tip].y = 0.2 if extended else 0.7
    return HandResult(
        landmarks=landmarks,
        handedness=handedness,
        wrist_pixel=(320, 240),
        confidence=confidence,
        detected=True,
    )


def _set_thumb(landmarks: list[Landmark], extended: bool, thumb_up: bool) -> None:
    landmarks[2].x = 0.50
    landmarks[3].x = 0.55
    landmarks[4].x = 0.72 if extended else 0.52
    landmarks[4].y = 0.2 if thumb_up else 0.6
