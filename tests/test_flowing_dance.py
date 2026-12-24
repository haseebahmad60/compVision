"""Unit tests for Flowing Dance gestures, state updates, and visual rendering."""

from __future__ import annotations

import tracemalloc
from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers.flowing_dance.gestures import classify_flowing_dance
from animevision.powers.flowing_dance.power import FlowingDancePower
from animevision.powers.power_context import PowerContext
from animevision.renderer.particles import ParticleSystem
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult


def _context() -> PowerContext:
    return PowerContext(
        config=ConfigManager("config/default.yaml", "config/powers.yaml"),
        particles=ParticleSystem(200),
        effects=MagicMock(),
        animation=MagicMock(),
        events=EventBus(),
        frame_size=(1280, 720),
    )


def _mock_hand(x: float, y: float, confidence: float = 0.85) -> list[HandResult]:
    h = HandResult(
        handedness="Right",
        landmarks=[Landmark(x, y, 0.0) for _ in range(21)],
        wrist_pixel=(int(x * 1280), int(y * 720)),
        detected=True,
        confidence=confidence,
    )
    return [h]


def test_flowing_dance_gesture_classification() -> None:
    """classify_flowing_dance generates a claim with confidence equal to active hand's confidence."""
    cfg = {
        "trigger_min_hand_confidence": 0.50,
        "priority": 2,
        "exclusive_group": "hand_cast",
        "cooldown_key": "water_cast",
    }

    # 1. No hands -> should be None
    claim = classify_flowing_dance([], cfg)
    assert claim is None

    # 2. Hand below confidence threshold -> should be None
    claim_low = classify_flowing_dance(_mock_hand(0.5, 0.5, 0.4), cfg)
    assert claim_low is None

    # 3. High confidence hand -> returns claim with matched confidence
    claim_high = classify_flowing_dance(_mock_hand(0.5, 0.5, 0.85), cfg)
    assert claim_high is not None
    assert claim_high.action == "flowing_dance"
    assert claim_high.confidence == 0.85


def test_flowing_dance_state_updates_and_decay() -> None:
    """FlowingDancePower updates coordinates queue size on movement and decays it on lost tracking."""
    power = FlowingDancePower()
    power.setup(_context())
    assert len(power._trail_points) == 0

    # 1. Append coordinates on active tracking
    power.update(_mock_hand(0.3, 0.3), None, 0.05)
    assert len(power._trail_points) == 1

    power.update(_mock_hand(0.35, 0.35), None, 0.05)
    assert len(power._trail_points) == 2
    assert power._trail_points[-1] == (448.0, 251.0)

    # 2. Lost tracking -> pops oldest/decay
    power.update([], None, 0.05)
    assert len(power._trail_points) == 1

    power.update([], None, 0.05)
    assert len(power._trail_points) == 0


def test_flowing_dance_buffer_stability_and_bounds() -> None:
    """Trail point buffer remains stable in identity and geometry stays bounded."""
    power = FlowingDancePower()
    power.setup(_context())

    # Build a small trail
    power.update(_mock_hand(0.3, 0.3), None, 0.05)
    power.update(_mock_hand(0.32, 0.32), None, 0.05)
    power.update(_mock_hand(0.34, 0.34), None, 0.05)

    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    assert power._visuals is not None
    buffer_id = id(power._visuals._point_buffer)

    power.draw(overlay)
    assert id(power._visuals._point_buffer) == buffer_id

    # Redraw identity checks
    power.draw(overlay)
    assert id(power._visuals._point_buffer) == buffer_id

    painted = np.count_nonzero(overlay[:, :, 3])
    # Bounded painting checks
    assert 100 < painted < (overlay.shape[0] * overlay.shape[1] // 8)


def test_flowing_dance_memory_soak() -> None:
    """Verify that execution loop memory remains stable after initial warm-up."""
    tracemalloc.start()

    power = FlowingDancePower()
    ctx = _context()
    power.setup(ctx)
    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)

    # Initial warm-up iterations
    for step in range(20):
        t = step * 0.1
        px = 0.5 + 0.1 * np.sin(t)
        py = 0.5 + 0.1 * np.cos(t)
        power.update(_mock_hand(px, py), None, 0.03)
        power.draw(overlay)

    # Take baseline snapshot
    snapshot1 = tracemalloc.take_snapshot()

    # Soak run (100 frames)
    for step in range(100):
        t = (step + 20) * 0.1
        px = 0.5 + 0.1 * np.sin(t)
        py = 0.5 + 0.1 * np.cos(t)
        power.update(_mock_hand(px, py), None, 0.03)
        power.draw(overlay)

    snapshot2 = tracemalloc.take_snapshot()
    tracemalloc.stop()

    # Compare snapshot difference
    stats = snapshot2.compare_to(snapshot1, "lineno")
    total_diff = sum(stat.size_diff for stat in stats)

    # Memory variation must remain strictly below 2.0 MB
    assert total_diff < 2 * 1024 * 1024
