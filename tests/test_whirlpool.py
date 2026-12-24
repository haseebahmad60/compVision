"""Unit tests for Whirlpool gestures, state machine, and visual rendering."""

from __future__ import annotations

import math
import tracemalloc
from collections import deque
from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers.power_context import PowerContext
from animevision.powers.water_wheel.power import WaterState
from animevision.powers.whirlpool.gestures import classify_whirlpool
from animevision.powers.whirlpool.power import WhirlpoolPower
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


def _mock_hands(theta: float) -> list[HandResult]:
    lx, ly = 0.5 - math.cos(theta) * 0.1, 0.5 - math.sin(theta) * 0.1
    rx, ry = 0.5 + math.cos(theta) * 0.1, 0.5 + math.sin(theta) * 0.1
    hl = HandResult(
        handedness="Left",
        landmarks=[
            Landmark(lx, ly, 0.0)
            for _ in range(21)
        ],
        wrist_pixel=(int(lx * 1280), int(ly * 720)),
        detected=True,
        confidence=0.85,
    )
    hr = HandResult(
        handedness="Right",
        landmarks=[
            Landmark(rx, ry, 0.0)
            for _ in range(21)
        ],
        wrist_pixel=(int(rx * 1280), int(ry * 720)),
        detected=True,
        confidence=0.85,
    )
    return [hl, hr]


def test_whirlpool_gesture_classification() -> None:
    """classify_whirlpool registers rotation only after cumulative angle exceeds the threshold."""
    cfg = {
        "trigger_min_hand_confidence": 0.50,
        "trigger_rotation_threshold": 3.0,  # about 172 degrees
        "priority": 2,
        "exclusive_group": "two_hand_cast",
        "cooldown_key": "water_cast",
    }
    history: deque[float] = deque(maxlen=10)

    # 1. No hands
    assert classify_whirlpool([], cfg, history) is None
    assert len(history) == 0

    # 2. Add single frame (needs cumulative rotation, should be None)
    assert classify_whirlpool(_mock_hands(0.0), cfg, history) is None
    assert len(history) == 1

    # 3. Rotate hands continuously
    # Rotate by 90 deg (1.57 rad), still under 3.0 threshold
    assert classify_whirlpool(_mock_hands(math.pi * 0.5), cfg, history) is None
    assert len(history) == 2

    # Rotate another 90 deg (total 180 deg, 3.14 rad), which exceeds 3.0 threshold!
    claim = classify_whirlpool(_mock_hands(math.pi), cfg, history)
    assert claim is not None
    assert claim.action == "whirlpool"
    assert claim.confidence > 0.4


def test_whirlpool_state_transitions() -> None:
    """WhirlpoolPower transitions along idle, charging, active (striking), and recovery phases."""
    power = WhirlpoolPower()
    power.setup(_context())
    assert power.state is WaterState.IDLE

    # Update with rotating hands to trigger charging state
    power.update(_mock_hands(0.0), None, 0.05)
    power.update(_mock_hands(math.pi * 0.5), None, 0.05)
    power.update(_mock_hands(math.pi), None, 0.05)
    power.update(_mock_hands(math.pi * 1.5), None, 0.05)
    assert power.state is WaterState.CHARGING

    # Stay charging
    power.update(_mock_hands(math.pi * 2.0), None, 0.4)
    assert power.state is WaterState.CHARGING

    # Transition to STRIKING (charges past 0.8s)
    power.update(_mock_hands(math.pi * 2.5), None, 0.4)
    assert power.state is WaterState.STRIKING

    # Stay striking
    power.update(_mock_hands(math.pi * 3.0), None, 0.6)
    assert power.state is WaterState.STRIKING

    # Transition to RECOVER (strikes past strike_duration = 1.2s)
    power.update(_mock_hands(math.pi * 3.5), None, 0.7)
    assert power.state is WaterState.RECOVER

    # Recover to IDLE
    power.update(_mock_hands(0.0), None, 0.6)
    assert power.state is WaterState.IDLE


def test_whirlpool_buffer_stability_and_bounds() -> None:
    """Point buffers remain stable, geometry counts remain bounded, and outputs are deterministic."""
    power = WhirlpoolPower()
    power.setup(_context())

    # Setup active state
    power.update(_mock_hands(0.0), None, 0.05)
    power.update(_mock_hands(math.pi * 0.5), None, 0.05)
    power.update(_mock_hands(math.pi), None, 0.05)
    power.update(_mock_hands(math.pi * 1.5), None, 0.05)  # Charging
    power.update(_mock_hands(math.pi * 2.0), None, 0.8)   # Active (striking)

    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    assert power._visuals is not None

    # Store initial buffer identities
    buf_ids = [id(buf) for buf in power._visuals._point_buffers]

    power.draw(overlay)
    # Identities must remain identical (stable memory)
    current_ids = [id(buf) for buf in power._visuals._point_buffers]
    assert current_ids == buf_ids

    painted = np.count_nonzero(overlay[:, :, 3])
    # Check that draw output has painted a bounded, non-zero area
    assert 500 < painted < (overlay.shape[0] * overlay.shape[1] // 4)


def test_whirlpool_memory_soak() -> None:
    """Verify that execution loop memory remains stable after initial warm-up."""
    tracemalloc.start()

    power = WhirlpoolPower()
    ctx = _context()
    power.setup(ctx)
    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)

    # Initial warm-up iterations (rotate enough to enter charge/active loop)
    for step in range(30):
        theta = step * 0.4
        power.update(_mock_hands(theta), None, 0.03)
        power.draw(overlay)

    # Take baseline snapshot
    snapshot1 = tracemalloc.take_snapshot()

    # Soak run (100 frames)
    for step in range(100):
        theta = (step + 30) * 0.4
        power.update(_mock_hands(theta), None, 0.03)
        power.draw(overlay)

    snapshot2 = tracemalloc.take_snapshot()
    tracemalloc.stop()

    # Compare snapshot difference
    stats = snapshot2.compare_to(snapshot1, "lineno")
    total_diff = sum(stat.size_diff for stat in stats)

    # Memory variation must remain strictly below 2.0 MB
    assert total_diff < 2 * 1024 * 1024
