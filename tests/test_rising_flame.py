"""Unit tests for the Rising Flame power plugin."""

from __future__ import annotations

import math
import tracemalloc
from typing import Any
from unittest.mock import MagicMock

import numpy as np

from animevision.core.events import EventBus
from animevision.powers.power_context import PowerContext
from animevision.powers.rising_flame.power import RisingFlamePower, RisingFlameState
from animevision.renderer.particles import ParticleSystem
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult


class MockConfig:
    """Mock config manager to isolate tests from file systems."""

    def __init__(self, preset: str = "cinematic", overrides: dict | None = None) -> None:
        self.preset = preset
        self.overrides = overrides or {}

    def get(self, dotted_key: str, default: Any = None) -> Any:
        if dotted_key == "effects.preset":
            return self.preset
        if dotted_key in self.overrides:
            return self.overrides[dotted_key]
        return default


def _context(preset: str = "cinematic", overrides: dict | None = None) -> PowerContext:
    return PowerContext(
        config=MockConfig(preset, overrides),  # type: ignore
        particles=ParticleSystem(200),
        effects=MagicMock(),
        animation=MagicMock(),
        events=EventBus(),
        frame_size=(1280, 720),
    )


def _mock_hand(
    x: float,
    y: float,
    handedness: str = "Right",
    confidence: float = 0.85,
) -> HandResult:
    return HandResult(
        handedness=handedness,
        landmarks=[Landmark(x, y, 0.0) for _ in range(21)],
        wrist_pixel=(int(x * 1280), int(y * 720)),
        detected=True,
        confidence=confidence,
    )


def test_rising_flame_gesture_detection() -> None:
    """Verify that rapid vertical slash triggers the STRIKING state."""
    power = RisingFlamePower()
    ctx = _context(overrides={"powers.rising_flame.speed_threshold": 2.5})
    power.setup(ctx)

    assert power.state == RisingFlameState.IDLE

    # 1. Slow movement (vy = (0.8 - 0.7) / 0.1 = 1.0 < 2.5) -> remains IDLE
    power.update([_mock_hand(0.5, 0.8)], None, 0.1)
    power.update([_mock_hand(0.5, 0.7)], None, 0.1)
    assert power.state == RisingFlameState.IDLE

    # Reset
    power._reset()

    # 2. Downward movement (vy = (0.5 - 0.7) / 0.1 = -2.0) -> remains IDLE
    power.update([_mock_hand(0.5, 0.5)], None, 0.1)
    power.update([_mock_hand(0.5, 0.7)], None, 0.1)
    assert power.state == RisingFlameState.IDLE

    # Reset
    power._reset()

    # 3. Rapid upward movement (vy = (0.8 - 0.5) / 0.1 = 3.0 > 2.5) -> triggers STRIKING
    power.update([_mock_hand(0.5, 0.8)], None, 0.1)
    power.update([_mock_hand(0.5, 0.5)], None, 0.1)
    assert power.state == RisingFlameState.STRIKING
    assert power._striking_hand == "Right"
    assert power._num_points == 1


def test_rising_flame_state_transitions() -> None:
    """Verify the state flow: IDLE -> STRIKING -> RECOVER -> IDLE."""
    power = RisingFlamePower()
    # Using 0.4s strike duration and 0.5s recover duration
    ctx = _context(overrides={
        "powers.rising_flame.speed_threshold": 2.0,
        "powers.rising_flame.strike_duration": 0.4,
        "powers.rising_flame.recover_duration": 0.5,
    })
    power.setup(ctx)

    # 1. Trigger Strike
    power.update([_mock_hand(0.5, 0.8)], None, 0.1)
    power.update([_mock_hand(0.5, 0.5)], None, 0.1)  # vy = 3.0
    assert power.state == RisingFlameState.STRIKING
    assert power._age == 0.0

    # 2. Strike for 0.3 seconds -> still STRIKING
    power.update([_mock_hand(0.5, 0.4)], None, 0.3)
    assert power.state == RisingFlameState.STRIKING
    assert math.isclose(power._age, 0.3)
    assert power._num_points == 2

    # 3. Exceed strike duration (total age 0.5s > 0.4s) -> transitions to RECOVER
    power.update([_mock_hand(0.5, 0.3)], None, 0.2)
    assert power.state == RisingFlameState.RECOVER
    assert power._age == 0.0

    # 4. Recover decays the trail
    initial_points = power._num_points
    power.update([], None, 0.1)
    assert power.state == RisingFlameState.RECOVER
    assert power._num_points < initial_points

    # 5. Exceed recover duration -> transitions to IDLE
    power.update([], None, 0.45)  # total recovery age 0.55s > 0.5s
    assert power.state == RisingFlameState.IDLE
    assert power._num_points == 0


def test_rising_flame_vertical_swing_offset() -> None:
    """Verify that screen offset only occurs during STRIKING and varies dynamically."""
    power = RisingFlamePower()
    ctx = _context(overrides={
        "powers.rising_flame.speed_threshold": 2.0,
        "powers.rising_flame.strike_duration": 0.4,
        "powers.rising_flame.swing_amplitude": 20.0,
        "powers.rising_flame.swing_frequency": 35.0,
    })
    power.setup(ctx)

    # In IDLE, offset is zero
    assert power.get_screen_offset() == (0.0, 0.0)

    # Trigger STRIKING
    power.update([_mock_hand(0.5, 0.8)], None, 0.1)
    power.update([_mock_hand(0.5, 0.4)], None, 0.1)  # vy = 4.0
    assert power.state == RisingFlameState.STRIKING

    # Under STRIKING, offset is (0, swing) where swing is non-zero
    # (since age is 0, swing = 0 initially, let's step dt)
    power.update([_mock_hand(0.5, 0.3)], None, 0.05)  # age = 0.05
    offset1 = power.get_screen_offset()
    assert offset1[0] == 0.0
    assert offset1[1] != 0.0

    # Age increases, offset changes dynamically
    power.update([_mock_hand(0.5, 0.2)], None, 0.05)  # age = 0.10
    offset2 = power.get_screen_offset()
    assert offset2[0] == 0.0
    assert offset2[1] != offset1[1]

    # transition to RECOVER
    power.update([], None, 0.3)
    assert power.state == RisingFlameState.RECOVER
    assert power.get_screen_offset() == (0.0, 0.0)


def test_rising_flame_buffer_stability_and_bounds() -> None:
    """Verify that trail buffers are preallocated and updated in-place."""
    power = RisingFlamePower()
    ctx = _context(preset="balanced")  # balanced has max_segments = 30
    power.setup(ctx)

    assert power._max_trail_length == 30
    buffer_id = id(power._trail_points)

    # Trigger strike and run updates
    power.update([_mock_hand(0.5, 0.8)], None, 0.1)
    power.update([_mock_hand(0.5, 0.5)], None, 0.1)
    power.update([_mock_hand(0.5, 0.2)], None, 0.1)

    # Verify ID is stable
    assert id(power._trail_points) == buffer_id

    # Draw to overlay
    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    power.draw(overlay)
    assert id(power._trail_points) == buffer_id

    # Verify drawing actually painted something
    painted = np.count_nonzero(overlay[:, :, 3])
    assert painted > 0
    # Bounded painting checks
    assert painted < (overlay.shape[0] * overlay.shape[1] // 4)


def test_rising_flame_memory_soak() -> None:
    """Verify that execution loop memory remains stable after initial warm-up (100 frames)."""
    tracemalloc.start()

    power = RisingFlamePower()
    ctx = _context(preset="cinematic")
    power.setup(ctx)
    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)

    # Warm-up phase
    for step in range(20):
        t = step * 0.1
        py = 0.8 - 0.02 * step  # upward motion
        power.update([_mock_hand(0.5, py)], None, 0.03)
        power.draw(overlay)

    # Baseline snapshot
    snapshot1 = tracemalloc.take_snapshot()

    # Soak run (100 frames)
    for step in range(100):
        # alternate states
        t = (step + 20) * 0.03
        py = 0.5 + 0.3 * math.sin(t)
        power.update([_mock_hand(0.5, py)], None, 0.03)
        power.draw(overlay)

    snapshot2 = tracemalloc.take_snapshot()
    tracemalloc.stop()

    stats = snapshot2.compare_to(snapshot1, "lineno")
    total_diff = sum(stat.size_diff for stat in stats)

    # Memory variation must remain strictly below 2.0 MB
    assert total_diff < 2 * 1024 * 1024
