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


# ---------------------------------------------------------------------------
# Regression tests for M3 stabilization
# ---------------------------------------------------------------------------


def test_left_hand_open_palm_is_recognized() -> None:
    """Open-palm on a Left hand is recognized correctly.

    Regression: the handedness-aware thumb check previously gave the wrong
    direction for Left hands, causing OPEN_PALM to return UNKNOWN.
    """
    result = _engine().evaluate([_hand([True, True, True, True, True], handedness="Left")])[0]

    assert result.gesture is GestureType.OPEN_PALM


def test_left_hand_thumbs_up_is_recognized() -> None:
    """Thumbs-up on a Left hand is recognized correctly."""
    result = _engine().evaluate(
        [_hand([True, False, False, False, False], handedness="Left", thumb_up=True)]
    )[0]

    assert result.gesture is GestureType.THUMBS_UP


def test_right_hand_closed_thumb_not_extended() -> None:
    """When the thumb is not extended on a Right hand the flag is False.

    Ensures the distance-fallback in _thumb_extended does not spuriously
    fire for curled-thumb landmarks.
    """
    from animevision.utils.geometry import fingers_extended

    result = _engine().evaluate([_hand([False, False, False, False, False])])[0]

    # The hand has all fingers curled; CLOSED_FIST must win, not OPEN_PALM.
    assert result.gesture is GestureType.CLOSED_FIST

    # Also verify at the geometry level.
    hand = _hand([False, False, False, False, False])
    flags = fingers_extended(hand)
    assert flags[0] is False, "Curled Right thumb must not appear extended"


def test_gesture_unknown_when_ambiguous() -> None:
    """An unrecognized finger pattern returns UNKNOWN, not a wrong label."""
    # Only the ring finger up: not a defined gesture.
    result = _engine().evaluate([_hand([False, False, False, True, False])])[0]

    assert result.gesture is GestureType.UNKNOWN


def test_palm_facing_open_palm() -> None:
    """An open palm facing the camera is recognized correctly."""
    # To simulate palm-facing Right hand: Index MCP is to the left of Pinky MCP.
    hand = _hand([True, True, True, True, True], handedness="Right")
    hand.landmarks[5].x = 0.45
    hand.landmarks[17].x = 0.55
    # The thumb tip is to the left of thumb MCP:
    hand.landmarks[2].x = 0.45
    hand.landmarks[3].x = 0.40
    hand.landmarks[4].x = 0.30

    result = _engine().evaluate([hand])[0]
    assert result.gesture is GestureType.OPEN_PALM


def test_back_facing_open_palm() -> None:
    """An open palm with back of hand facing the camera is recognized correctly."""
    # To simulate back-facing Right hand: Index MCP is to the right of Pinky MCP.
    hand = _hand([True, True, True, True, True], handedness="Right")
    hand.landmarks[5].x = 0.55
    hand.landmarks[17].x = 0.45
    # The thumb tip is to the right of thumb MCP:
    hand.landmarks[2].x = 0.55
    hand.landmarks[3].x = 0.60
    hand.landmarks[4].x = 0.70

    result = _engine().evaluate([hand])[0]
    assert result.gesture is GestureType.OPEN_PALM


def test_closed_fist_side() -> None:
    """A closed fist in a side orientation (horizontal/rotated) is recognized correctly."""
    hand = _hand([False, False, False, False, False], handedness="Right")
    # Rotate all coordinates 90 degrees around (0.5, 0.5) to simulate side orientation
    for lm in hand.landmarks:
        x_orig, y_orig = lm.x, lm.y
        lm.x = 0.5 + (y_orig - 0.5)
        lm.y = 0.5 - (x_orig - 0.5)

    result = _engine().evaluate([hand])[0]
    assert result.gesture is GestureType.CLOSED_FIST


def test_thumbs_up_not_classified_as_fist() -> None:
    """Thumbs up should never be classified as closed fist."""
    hand = _hand([True, False, False, False, False], handedness="Right", thumb_up=True)
    result = _engine().evaluate([hand])[0]
    assert result.gesture is not GestureType.CLOSED_FIST


def test_uncertain_hand_returns_unknown_due_to_ratio() -> None:
    """An uncertain hand with halfway curled fingers returns UNKNOWN."""
    hand = _hand([True, True, True, True, True], handedness="Right")
    # Move index tip to the right to bend it slightly, dropping the ratio below threshold
    hand.landmarks[8].x = 0.65
    hand.landmarks[8].y = 0.5

    result = _engine().evaluate([hand])[0]
    assert result.gesture is GestureType.UNKNOWN


def test_thumbs_up_is_never_classified_as_closed_fist() -> None:
    """A thumbs up is never classified as closed fist."""
    hand = _hand([True, False, False, False, False], thumb_up=True)
    result = _engine().evaluate([hand])[0]
    assert result.gesture is GestureType.THUMBS_UP
    assert result.gesture is not GestureType.CLOSED_FIST


def test_closed_fist_with_thumb_tucked_is_closed_fist() -> None:
    """A closed fist with thumb curled/tucked is classified as closed fist."""
    hand = _hand([False, False, False, False, False], thumb_up=False)
    result = _engine().evaluate([hand])[0]
    assert result.gesture is GestureType.CLOSED_FIST


def test_closed_fist_with_thumb_upward_is_unknown() -> None:
    """A closed fist with thumb extended upward is thumbs-up or UNKNOWN, not closed fist."""
    hand = _hand([False, False, False, False, False], thumb_up=True)
    result = _engine().evaluate([hand])[0]
    assert result.gesture is GestureType.UNKNOWN
    assert result.gesture is not GestureType.CLOSED_FIST


def test_ambiguous_thumb_returns_unknown() -> None:
    """An ambiguous thumb (pointing up but not extended) returns UNKNOWN."""
    hand = _hand([False, False, False, False, False], thumb_up=True)
    result = _engine().evaluate([hand])[0]
    assert result.gesture is GestureType.UNKNOWN


def test_closed_fist_disabled_by_default() -> None:
    """Closed fist evaluates to UNKNOWN under default disabled config."""
    hand = _hand([False, False, False, False, False], thumb_up=False)
    result = _engine(enable_closed_fist=False).evaluate([hand])[0]
    assert result.gesture is GestureType.UNKNOWN
    assert result.gesture is not GestureType.CLOSED_FIST


def test_closed_fist_enabled_by_config() -> None:
    """Closed fist is recognized when explicitly enabled by config."""
    hand = _hand([False, False, False, False, False], thumb_up=False)
    result = _engine(enable_closed_fist=True).evaluate([hand])[0]
    assert result.gesture is GestureType.CLOSED_FIST






def _engine(
    *,
    bus: EventBus | None = None,
    min_hand_confidence: float = 0.45,
    min_gesture_confidence: float = 0.7,
    stability_frames: int = 3,
    finger_extension_ratio: float = 0.82,
    thumb_extension_ratio: float = 0.70,
    thumb_direction_tolerance: float = -0.15,
    debounce_window: int = 5,
    enable_closed_fist: bool = True,
) -> GestureEngine:
    cfg = SimpleNamespace(
        min_hand_confidence=min_hand_confidence,
        min_gesture_confidence=min_gesture_confidence,
        stability_frames=stability_frames,
        thumb_up_min_vertical_delta=0.06,
        finger_extension_ratio=finger_extension_ratio,
        thumb_extension_ratio=thumb_extension_ratio,
        thumb_direction_tolerance=thumb_direction_tolerance,
        debounce_window=debounce_window,
        enable_closed_fist=enable_closed_fist,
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
    # Set anatomically realistic MCP heights to allow knuckle checks
    landmarks[3].y = 0.7  # Thumb MCP
    for mcp in (5, 9, 13, 17):
        landmarks[mcp].y = 0.6  # Knuckles
    _set_thumb(landmarks, flags[0], thumb_up, handedness)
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


def _set_thumb(landmarks: list[Landmark], extended: bool, thumb_up: bool, handedness: str = "Right") -> None:
    landmarks[2].x = 0.50  # CMC
    landmarks[3].x = 0.55 if handedness == "Right" else 0.45  # MCP
    if extended:
        # Right hand: thumb extends to higher x; Left hand: to lower x.
        landmarks[4].x = 0.72 if handedness == "Right" else 0.38
    else:
        # not extended: tip stays close to MCP
        landmarks[4].x = 0.52 if handedness == "Right" else 0.48
    landmarks[4].y = 0.2 if thumb_up else 0.65


