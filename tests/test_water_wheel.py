"""Unit tests for Water Wheel gestures, conflict policy, and visual rendering."""

from __future__ import annotations

import tracemalloc
from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.gesture.conflict_policy import GestureClaim, GestureConflictPolicy
from animevision.powers.power_context import PowerContext
from animevision.powers.water_wheel.gestures import classify_water_wheel
from animevision.powers.water_wheel.power import WaterState, WaterWheelPower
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
    )


def _pose_waist(*, wrist_close: bool = True, elbows_flared: bool = True) -> PoseResult:
    landmarks = [Landmark(0.5, 0.6, 0.9) for _ in range(33)]  # Default visibility 0.9
    # Hips (23, 24) y = 0.7 (Waist level)
    landmarks[23] = Landmark(0.40, 0.70, 0.9)
    landmarks[24] = Landmark(0.60, 0.70, 0.9)

    # Shoulders (11, 12)
    landmarks[11] = Landmark(0.42, 0.40, 0.9)
    landmarks[12] = Landmark(0.58, 0.40, 0.9)

    # Wrists (15, 16)
    if wrist_close:
        # Close to waist vertically
        landmarks[15] = Landmark(0.41, 0.72, 0.9)
        landmarks[16] = Landmark(0.59, 0.72, 0.9)
    else:
        # Far from waist vertically
        landmarks[15] = Landmark(0.41, 0.20, 0.9)
        landmarks[16] = Landmark(0.59, 0.20, 0.9)

    # Elbows (13, 14)
    if elbows_flared:
        # Flared beyond shoulder span (shoulder span is 0.16, so elbows should be > 0.16 * 1.15 = 0.184 apart)
        landmarks[13] = Landmark(0.30, 0.50, 0.9)
        landmarks[14] = Landmark(0.70, 0.50, 0.9)
    else:
        # Not flared
        landmarks[13] = Landmark(0.43, 0.50, 0.9)
        landmarks[14] = Landmark(0.57, 0.50, 0.9)

    return PoseResult(landmarks=landmarks, detected=True)


def test_conflict_policy_resolution() -> None:
    """GestureConflictPolicy filters by cooldown and selects the winning claim by priority/confidence."""
    policy = GestureConflictPolicy()

    claim_a = GestureClaim("water_wheel", priority=2, confidence=0.8, exclusive_group="body_cast", cooldown_key="water")
    claim_b = GestureClaim("fire_tiger", priority=3, confidence=0.7, exclusive_group="body_cast", cooldown_key="fire")
    claim_c = GestureClaim("whirlpool", priority=3, confidence=0.9, exclusive_group="body_cast", cooldown_key="water")

    # 1. Standard resolution (fire_tiger wins on priority)
    winner = policy.resolve([claim_a, claim_b])
    assert winner is claim_b

    # 2. Cooldown filter (fire_tiger is on cooldown, so water_wheel wins)
    policy.trigger_cooldown("fire", 1.0)
    winner = policy.resolve([claim_a, claim_b])
    assert winner is claim_a

    # 3. High confidence tie-breaker (whirlpool wins over fire_tiger on confidence when cooldown is inactive)
    policy.update(1.2)  # Cooldown expired
    winner = policy.resolve([claim_b, claim_c])
    assert winner is claim_c


def test_water_wheel_pose_classification() -> None:
    """classify_water_wheel computes correct claim and dynamic confidence based on configuration."""
    cfg = {
        "trigger_wrist_hip_dist": 0.15,
        "trigger_elbow_flare_ratio": 1.15,
        "priority": 2,
        "exclusive_group": "body_cast",
        "cooldown_key": "water_cast",
    }

    # 1. Correct pose
    claim = classify_water_wheel(_pose_waist(wrist_close=True, elbows_flared=True), cfg)
    assert claim is not None
    assert claim.action == "water_wheel"
    assert claim.exclusive_group == "body_cast"
    assert 0.5 < claim.confidence <= 1.0

    # 2. Incorrect wrists (too high/low)
    claim_bad_wrists = classify_water_wheel(_pose_waist(wrist_close=False, elbows_flared=True), cfg)
    assert claim_bad_wrists is None

    # 3. Incorrect elbows (not flared)
    claim_bad_elbows = classify_water_wheel(_pose_waist(wrist_close=True, elbows_flared=False), cfg)
    assert claim_bad_elbows is None


def test_water_wheel_state_transitions() -> None:
    """WaterWheelPower updates correctly along idle, charging, striking, and recovery phases."""
    power = WaterWheelPower()
    power.setup(_context())
    assert power.state is WaterState.IDLE

    # Transition to CHARGING
    pose_ok = _pose_waist(wrist_close=True, elbows_flared=True)
    power.update([], pose_ok, 0.05)
    assert power.state is WaterState.CHARGING

    # Stay charging
    power.update([], pose_ok, 0.5)
    assert power.state is WaterState.CHARGING

    # Transition to STRIKING (charges past 0.8s)
    power.update([], pose_ok, 0.3)
    assert power.state is WaterState.STRIKING

    # Stay striking
    power.update([], pose_ok, 0.4)
    assert power.state is WaterState.STRIKING

    # Transition to RECOVER (strikes past strike_duration = 0.75s)
    power.update([], pose_ok, 0.4)
    assert power.state is WaterState.RECOVER

    # Recover to IDLE
    power.update([], pose_ok, 0.6)
    assert power.state is WaterState.IDLE


def test_water_wheel_buffer_stability_and_determinism() -> None:
    """Visual points buffer remains stable in identity and geometry stays bounded."""
    power = WaterWheelPower()
    power.setup(_context())

    pose_ok = _pose_waist(wrist_close=True, elbows_flared=True)
    power.update([], pose_ok, 0.05)  # Charging
    power.update([], pose_ok, 0.85)  # Striking

    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    assert power._visuals is not None
    buffer_id = id(power._visuals._point_buffer)

    # First draw
    power.draw(overlay)
    assert id(power._visuals._point_buffer) == buffer_id

    # Second draw (identity must remain identical)
    power.draw(overlay)
    assert id(power._visuals._point_buffer) == buffer_id

    # Output count verification (ensure visual overlay has bounded painted pixels)
    painted = np.count_nonzero(overlay[:, :, 3])
    assert 1000 < painted < (overlay.shape[0] * overlay.shape[1] // 4)


def test_water_wheel_memory_soak() -> None:
    """Verify that execution loop memory remains stable after initial warm-up."""
    tracemalloc.start()

    power = WaterWheelPower()
    ctx = _context()
    power.setup(ctx)
    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    pose_ok = _pose_waist(wrist_close=True, elbows_flared=True)

    # Initial warm-up iterations
    for _ in range(5):
        power.update([], pose_ok, 0.03)
        power.draw(overlay)

    # Take baseline snapshot
    snapshot1 = tracemalloc.take_snapshot()

    # Soak run (100 frames)
    for _ in range(100):
        power.update([], pose_ok, 0.03)
        power.draw(overlay)

    snapshot2 = tracemalloc.take_snapshot()
    tracemalloc.stop()

    # Compare snapshot difference
    stats = snapshot2.compare_to(snapshot1, "lineno")
    total_diff = sum(stat.size_diff for stat in stats)

    # Memory variation must remain strictly below 2.0 MB
    assert total_diff < 2 * 1024 * 1024
