"""Unit tests for Flame Tiger gestures, state transitions, buffer stability, and memory footprint."""

from __future__ import annotations

import tracemalloc
from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers.flame_tiger.power import FlameState, FlameTigerPower
from animevision.powers.power_context import PowerContext
from animevision.renderer.particles import ParticleSystem
from animevision.vision.base_tracker import Landmark
from animevision.vision.pose import PoseResult


def _context() -> PowerContext:
    return PowerContext(
        config=ConfigManager("config/default.yaml", "config/powers.yaml"),
        particles=ParticleSystem(200),
        effects=MagicMock(),
        animation=MagicMock(),
        events=EventBus(),
        frame_size=(1280, 720),
        post_fx=MagicMock(),
    )

def _pose(x15: float, y15: float, z15: float, x16: float, y16: float, z16: float) -> PoseResult:
    landmarks = [Landmark(0.5, 0.5, 0.0) for _ in range(33)]
    landmarks[15] = Landmark(x15, y15, z15)
    landmarks[16] = Landmark(x16, y16, z16)
    return PoseResult(landmarks=landmarks, detected=True)

def test_crossed_wrist_classification() -> None:
    """Verify that crossed wrists triggers the charging state, while uncrossed does not."""
    power = FlameTigerPower()
    power.setup(_context())
    assert power.state is FlameState.IDLE

    # 1. Far wrists: lm15 at (0.3, 0.5, 0.0), lm16 at (0.6, 0.5, 0.0) -> distance = 0.3
    pose_far = _pose(0.3, 0.5, 0.0, 0.6, 0.5, 0.0)
    power.update([], pose_far, 0.05)
    assert power.state is FlameState.IDLE

    # 2. Crossed wrists: lm15 at (0.45, 0.5, 0.0), lm16 at (0.50, 0.5, 0.0) -> distance = 0.05 < 0.16
    pose_crossed = _pose(0.45, 0.5, 0.0, 0.50, 0.5, 0.0)
    power.update([], pose_crossed, 0.05)
    assert power.state is FlameState.CHARGING

def test_strike_speed_triggers() -> None:
    """Verify that a fast outward slash triggers striking, but a slow separation does not."""
    power = FlameTigerPower()
    power.setup(_context())

    # 1. Idle -> Crossed wrists (dist = 0.05)
    pose1 = _pose(0.45, 0.5, 0.0, 0.50, 0.5, 0.0)
    power.update([], pose1, 0.05)
    assert power.state is FlameState.CHARGING

    # 2. Slow separation (dist = 0.08, speed = 0.03 / 0.05 = 0.6 < 2.0)
    pose2 = _pose(0.43, 0.5, 0.0, 0.51, 0.5, 0.0)
    power.update([], pose2, 0.05)
    assert power.state is FlameState.CHARGING

    # 3. Rapid separation (dist = 0.35, speed = (0.35 - 0.08) / 0.05 = 5.4 > 2.0)
    pose3 = _pose(0.30, 0.5, 0.0, 0.65, 0.5, 0.0)
    power.update([], pose3, 0.05)
    assert power.state is FlameState.STRIKING

def test_state_transitions() -> None:
    """Test full state machine lifecycle: IDLE -> CHARGING -> STRIKING -> RECOVER -> IDLE."""
    power = FlameTigerPower()
    power.setup(_context())
    assert power.state is FlameState.IDLE

    # IDLE -> CHARGING
    pose_crossed = _pose(0.45, 0.5, 0.0, 0.50, 0.5, 0.0)
    power.update([], pose_crossed, 0.05)
    assert power.state is FlameState.CHARGING

    # CHARGING -> STRIKING
    pose_slash = _pose(0.20, 0.5, 0.0, 0.70, 0.5, 0.0)
    power.update([], pose_slash, 0.05)
    assert power.state is FlameState.STRIKING

    # STRIKING duration check (lasts 0.8s)
    power.update([], None, 0.4)
    assert power.state is FlameState.STRIKING
    power.update([], None, 0.45)
    assert power.state is FlameState.RECOVER

    # RECOVER duration check (lasts 0.4s)
    power.update([], None, 0.2)
    assert power.state is FlameState.RECOVER
    power.update([], None, 0.25)
    assert power.state is FlameState.IDLE

def test_buffer_stability() -> None:
    """Verify that buffer pointers and views remain stable and no allocations occur during drawing."""
    power = FlameTigerPower()
    power.setup(_context())

    # Get original memory address/pointer of the preallocated buffers
    ribbon_address = power._ribbon_points.__array_interface__['data'][0]
    face_address = power._tiger_face_buffer.__array_interface__['data'][0]

    # Transition to strike state to allow draw() logic to run
    pose_crossed = _pose(0.45, 0.5, 0.0, 0.50, 0.5, 0.0)
    power.update([], pose_crossed, 0.05)
    pose_slash = _pose(0.20, 0.5, 0.0, 0.70, 0.5, 0.0)
    power.update([], pose_slash, 0.05)

    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    power.draw(overlay)

    # Verify memory address has not changed (zero-allocation)
    assert power._ribbon_points.__array_interface__['data'][0] == ribbon_address
    assert power._tiger_face_buffer.__array_interface__['data'][0] == face_address

    # Change presets and verify addresses are still consistent
    power._apply_preset("performance")
    power.draw(overlay)
    assert power._ribbon_points.__array_interface__['data'][0] == ribbon_address
    assert power._tiger_face_buffer.__array_interface__['data'][0] == face_address

    power._apply_preset("cinematic")
    power.draw(overlay)
    assert power._ribbon_points.__array_interface__['data'][0] == ribbon_address
    assert power._tiger_face_buffer.__array_interface__['data'][0] == face_address

def test_memory_soak() -> None:
    """Verify that execution loop memory remains stable after initial warm-up."""
    tracemalloc.start()
    power = FlameTigerPower()
    ctx = _context()
    power.setup(ctx)
    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)

    # Warm-up iterations (20 frames)
    for step in range(20):
        if step % 10 < 3:
            pose = _pose(0.45, 0.5, 0.0, 0.50, 0.5, 0.0)
        elif step % 10 == 3:
            pose = _pose(0.20, 0.5, 0.0, 0.70, 0.5, 0.0)
        else:
            pose = None
        power.update([], pose, 0.03)
        power.draw(overlay)

    # Take baseline snapshot
    snapshot1 = tracemalloc.take_snapshot()

    # Soak run (100 frames)
    for step in range(100):
        if step % 10 < 3:
            pose = _pose(0.45, 0.5, 0.0, 0.50, 0.5, 0.0)
        elif step % 10 == 3:
            pose = _pose(0.20, 0.5, 0.0, 0.70, 0.5, 0.0)
        else:
            pose = None
        power.update([], pose, 0.03)
        power.draw(overlay)

    snapshot2 = tracemalloc.take_snapshot()
    tracemalloc.stop()

    # Compare snapshot difference
    stats = snapshot2.compare_to(snapshot1, "lineno")
    total_diff = sum(stat.size_diff for stat in stats)

    # Memory variation must remain strictly below 2.0 MB
    assert total_diff < 2 * 1024 * 1024
