"""Tests for gesture lifecycle events."""

from __future__ import annotations

from types import SimpleNamespace

from animevision.core.events import (
    EventBus,
    GestureActiveEvent,
    GestureEndedEvent,
    GestureStartedEvent,
)
from animevision.gesture.gesture_engine import GestureEngine
from animevision.gesture.gesture_types import GestureType
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult


def test_gesture_lifecycle_transitions() -> None:
    """Verifies GestureStartedEvent, GestureActiveEvent, and GestureEndedEvent triggers."""
    bus = EventBus()
    engine = _engine(bus=bus, stability_frames=2)

    events: list[tuple[type, str, GestureType]] = []
    bus.subscribe(
        GestureStartedEvent,
        lambda e: events.append((GestureStartedEvent, e.handedness, e.gesture)),
    )
    bus.subscribe(
        GestureActiveEvent,
        lambda e: events.append((GestureActiveEvent, e.handedness, e.gesture)),
    )
    bus.subscribe(
        GestureEndedEvent,
        lambda e: events.append((GestureEndedEvent, e.handedness, e.gesture)),
    )

    # 1. First frame: raw gesture is recognized, but stable=False since stability_frames=2.
    # No lifecycle events should fire.
    hand = _hand([True, True, True, True, True])
    engine.evaluate([hand])
    assert len(events) == 0

    # 2. Second frame: gesture becomes stable. GestureStartedEvent should fire.
    engine.evaluate([hand])
    assert len(events) == 1
    assert events[0] == (GestureStartedEvent, "Right", GestureType.OPEN_PALM)
    events.clear()

    # 3. Third frame: same stable gesture remains active. GestureActiveEvent should fire.
    engine.evaluate([hand])
    assert len(events) == 1
    assert events[0] == (GestureActiveEvent, "Right", GestureType.OPEN_PALM)
    events.clear()

    # 4. Fourth frame: hand switches to curled (Fist/UNKNOWN). GestureEndedEvent should fire.
    curled = _hand([False, False, False, False, False])
    engine.evaluate([curled])
    assert len(events) == 1
    assert events[0] == (GestureEndedEvent, "Right", GestureType.OPEN_PALM)
    events.clear()


def test_gesture_lifecycle_hand_disappearance() -> None:
    """Verifies GestureEndedEvent triggers if hand disappears entirely."""
    bus = EventBus()
    engine = _engine(bus=bus, stability_frames=1)

    events: list[tuple[type, str, GestureType]] = []
    bus.subscribe(
        GestureEndedEvent,
        lambda e: events.append((GestureEndedEvent, e.handedness, e.gesture)),
    )

    # Hand detected with open palm (stable=True immediately since stability_frames=1)
    hand = _hand([True, True, True, True, True])
    engine.evaluate([hand])

    # Send empty hand list (hand disappears)
    engine.evaluate([])
    assert len(events) == 1
    assert events[0] == (GestureEndedEvent, "Right", GestureType.OPEN_PALM)


def _engine(*, bus: EventBus, stability_frames: int = 2) -> GestureEngine:
    cfg = SimpleNamespace(
        min_hand_confidence=0.45,
        min_gesture_confidence=0.7,
        stability_frames=stability_frames,
        thumb_up_min_vertical_delta=0.06,
        finger_extension_ratio=0.82,
        thumb_extension_ratio=0.70,
        thumb_direction_tolerance=-0.15,
        debounce_window=1,  # disable debounce for deterministic frame testing
        enable_closed_fist=True,
    )
    return GestureEngine(SimpleNamespace(config=SimpleNamespace(gestures=cfg)), bus)


def _hand(flags: list[bool], handedness: str = "Right") -> HandResult:
    landmarks = [Landmark(x=0.5, y=0.8, z=0.0) for _ in range(21)]
    landmarks[3].y = 0.7  # MCP
    for mcp in (5, 9, 13, 17):
        landmarks[mcp].y = 0.6
    # thumb setup
    landmarks[2].x = 0.50
    landmarks[3].x = 0.55 if handedness == "Right" else 0.45
    if flags[0]:
        landmarks[4].x = 0.72 if handedness == "Right" else 0.38
    else:
        landmarks[4].x = 0.52 if handedness == "Right" else 0.48
    landmarks[4].y = 0.65
    for extended, tip, pip in zip(flags[1:], [8, 12, 16, 20], [6, 10, 14, 18], strict=True):
        landmarks[pip].y = 0.5
        landmarks[tip].y = 0.2 if extended else 0.7
    return HandResult(
        landmarks=landmarks,
        handedness=handedness,
        wrist_pixel=(320, 240),
        confidence=0.95,
        detected=True,
    )
