"""Tests for the gesture debounce voting system."""

from __future__ import annotations

from animevision.gesture.gesture_types import GestureType
from tests.test_gesture_engine import _engine, _hand


def test_debounce_window_suppresses_flicker() -> None:
    """A window size of 5 suppresses single-frame anomalies."""
    # Create engine with debounce_window=5
    engine = _engine(debounce_window=5, stability_frames=3)

    # Hand sequence with a single-frame flicker: POINT, POINT, CLOSED_FIST, POINT, POINT
    h_point = _hand([False, True, False, False, False], handedness="Right")
    h_fist = _hand([False, False, False, False, False], handedness="Right")

    r1 = engine.evaluate([h_point])[0]  # Window: [POINT] -> Majority: POINT (1/1)
    assert r1.gesture is GestureType.POINT

    r2 = engine.evaluate([h_point])[0]  # Window: [POINT, POINT] -> Majority: POINT (2/2)
    assert r2.gesture is GestureType.POINT

    r3 = engine.evaluate([h_fist])[0]  # Window: [POINT, POINT, FIST] -> Majority: POINT (2/3)
    assert r3.gesture is GestureType.POINT

    r4 = engine.evaluate([h_point])[
        0
    ]  # Window: [POINT, POINT, FIST, POINT] -> Majority: POINT (3/4)
    assert r4.gesture is GestureType.POINT


def test_debounce_window_transitions_on_majority() -> None:
    """Engine transitions to a new gesture once it secures a majority in the window."""
    engine = _engine(debounce_window=5)

    h_point = _hand([False, True, False, False, False])
    h_open = _hand([True, True, True, True, True])

    # Window fills with POINT
    for _ in range(3):
        engine.evaluate([h_point])

    # Transition sequence: 3x OPEN_PALM
    r1 = engine.evaluate([h_open])[
        0
    ]  # Window: [POINT, POINT, POINT, POINT, OPEN] -> Mode: POINT (4/5)
    assert r1.gesture is GestureType.POINT

    r2 = engine.evaluate([h_open])[
        0
    ]  # Window: [POINT, POINT, POINT, OPEN, OPEN] -> Mode: POINT (3/5)
    assert r2.gesture is GestureType.POINT

    r3 = engine.evaluate([h_open])[
        0
    ]  # Window: [POINT, POINT, OPEN, OPEN, OPEN] -> Mode: OPEN (3/5) -> Transition!
    assert r3.gesture is GestureType.OPEN_PALM


def test_debounce_disabled_when_window_size_is_one() -> None:
    """Window size of 1 reacts immediately to every change (raw M3 behavior)."""
    engine = _engine(debounce_window=1)

    h_point = _hand([False, True, False, False, False])
    h_fist = _hand([False, False, False, False, False])

    r1 = engine.evaluate([h_point])[0]
    assert r1.gesture is GestureType.POINT

    r2 = engine.evaluate([h_fist])[0]
    assert r2.gesture is GestureType.CLOSED_FIST


def test_debounce_unsure_returns_unknown() -> None:
    """If no gesture has a majority, it returns UNKNOWN (prefers UNKNOWN over wrong)."""
    # Using window size of 4 to easily create a 2-2 tie
    engine = _engine(debounce_window=4)

    h_point = _hand([False, True, False, False, False])
    h_fist = _hand([False, False, False, False, False])

    # Sequence: POINT, POINT, FIST, FIST
    engine.evaluate([h_point])
    engine.evaluate([h_point])
    engine.evaluate([h_fist])
    r4 = engine.evaluate([h_fist])[
        0
    ]  # Window: [POINT, POINT, FIST, FIST] -> Tie (2 vs 2) -> UNKNOWN

    assert r4.gesture is GestureType.UNKNOWN
