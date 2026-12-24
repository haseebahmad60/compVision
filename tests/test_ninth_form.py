"""Unit tests for the Ninth Form power plugin."""

from __future__ import annotations

import tracemalloc
from unittest.mock import MagicMock

import numpy as np
import pytest

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers.ninth_form.power import NinthFormPower, NinthFormState
from animevision.powers.power_context import PowerContext
from animevision.renderer.particles import ParticleSystem
from animevision.renderer.post_fx_controller import PostFxController
from animevision.vision.base_tracker import Landmark
from animevision.vision.pose import PoseResult


def _context(preset: str = "balanced") -> PowerContext:
    post_fx = PostFxController()
    post_fx.preset = preset
    return PowerContext(
        config=ConfigManager("config/default.yaml", "config/powers.yaml"),
        particles=ParticleSystem(200),
        effects=MagicMock(),
        animation=MagicMock(),
        events=EventBus(),
        frame_size=(1280, 720),
        post_fx=post_fx,
    )


def _pose(*, near_shoulders: bool = False) -> PoseResult:
    landmarks = [Landmark(0.5, 0.6, 0.0) for _ in range(33)]
    # Left shoulder (11), Right shoulder (12)
    landmarks[11] = Landmark(0.42, 0.46, 0.0)
    landmarks[12] = Landmark(0.58, 0.46, 0.0)

    if near_shoulders:
        # Distance < 0.12 from shoulders
        landmarks[15] = Landmark(0.42, 0.48, 0.0)  # Left wrist (15)
        landmarks[16] = Landmark(0.58, 0.48, 0.0)  # Right wrist (16)
    else:
        # Distance >= 0.12
        landmarks[15] = Landmark(0.42, 0.65, 0.0)
        landmarks[16] = Landmark(0.58, 0.65, 0.0)

    return PoseResult(landmarks=landmarks, detected=True)


def test_ninth_form_hold_gesture_and_charging_transitions() -> None:
    """Verify shoulder-wrist hold gestures and state transitions to charging and cancelation."""
    power = NinthFormPower()
    ctx = _context()
    power.setup(ctx)

    # Starts in IDLE
    assert power.state is NinthFormState.IDLE

    # No pose or hands-free should stay IDLE
    power.update([], None, 0.1)
    assert power.state is NinthFormState.IDLE

    # Update with hands away from shoulders stays IDLE
    power.update([], _pose(near_shoulders=False), 0.1)
    assert power.state is NinthFormState.IDLE

    # Wrists near shoulders starts charging
    power.update([], _pose(near_shoulders=True), 0.05)
    assert power.state is NinthFormState.CHARGING
    assert power._charge_timer == 0.05

    # Accumulate charge (less than 1.5s)
    power.update([], _pose(near_shoulders=True), 0.5)
    assert power.state is NinthFormState.CHARGING
    assert pytest.approx(power._charge_timer) == 0.55

    # Move wrists away before 1.5s should reset to IDLE
    power.update([], _pose(near_shoulders=False), 0.1)
    assert power.state is NinthFormState.IDLE
    assert power._charge_timer == 0.0

    # Hold for >1.5s and then release triggers strike
    power.update([], _pose(near_shoulders=True), 0.05)
    assert power.state is NinthFormState.CHARGING

    # Accumulate 1.6s
    power.update([], _pose(near_shoulders=True), 1.6)
    assert power.state is NinthFormState.CHARGING
    assert power._charge_timer > 1.5

    # Release triggers strike
    power.update([], _pose(near_shoulders=False), 0.05)
    assert power.state is NinthFormState.STRIKING
    assert power._cooldown_remaining > 0.0


def test_ninth_form_striking_recoil_and_recovery() -> None:
    """Verify recoil post-fx activation and state machine timeline up to idle recovery."""
    power = NinthFormPower()
    ctx = _context("cinematic")
    power.setup(ctx)

    # Force transition into STRIKING
    power.update([], _pose(near_shoulders=True), 0.05)
    power.update([], _pose(near_shoulders=True), 1.60)
    power.update([], _pose(near_shoulders=False), 0.05)
    assert power.state is NinthFormState.STRIKING

    # Verify recoil post-fx values
    p_fx = ctx.post_fx
    assert p_fx is not None
    assert p_fx.zoom_target == 1.20
    assert p_fx.shake_amplitude == 25.0
    assert p_fx.contrast == 1.5
    assert p_fx.saturation == 0.2
    assert p_fx.chromatic_offset == 15

    # Stays striking for strike_duration (0.8s)
    power.update([], None, 0.4)
    assert power.state is NinthFormState.STRIKING

    # Verify post-fx is still active during strike
    assert p_fx.contrast == 1.5
    assert p_fx.chromatic_offset == 15

    # Exceed strike_duration -> transitions to RECOVER and cleans up post-fx
    power.update([], None, 0.45)
    assert power.state is NinthFormState.RECOVER
    assert p_fx.chromatic_offset == 0
    assert p_fx.contrast == 1.0
    assert p_fx.saturation == 1.0

    # During recovery, hold gesture should NOT start charging
    power.update([], _pose(near_shoulders=True), 0.5)
    assert power.state is NinthFormState.RECOVER

    # Exceed recover_duration (2.0s) -> transitions to IDLE
    power.update([], None, 1.6)
    assert power.state is NinthFormState.IDLE


def test_ninth_form_cooldown_limit() -> None:
    """Verify that the power cannot be triggered again while cooldown is active."""
    power = NinthFormPower()
    ctx = _context()
    power.setup(ctx)

    # Force strike
    power.update([], _pose(near_shoulders=True), 0.05)
    power.update([], _pose(near_shoulders=True), 1.60)
    power.update([], _pose(near_shoulders=False), 0.05)
    assert power.state is NinthFormState.STRIKING

    # Manually transition to IDLE with a remaining cooldown
    power.state = NinthFormState.IDLE
    power._cooldown_remaining = 1.5

    # Gesture should not start charging
    power.update([], _pose(near_shoulders=True), 0.1)
    assert power.state is NinthFormState.IDLE

    # Let cooldown expire
    power.update([], None, 1.5)
    assert power._cooldown_remaining == 0.0

    # Gesture now triggers charging
    power.update([], _pose(near_shoulders=True), 0.05)
    assert power.state is NinthFormState.CHARGING


def test_ninth_form_performance_preset() -> None:
    """Verify that desaturated high-contrast grading and chromatic aberration are disabled in performance preset."""
    power = NinthFormPower()
    ctx = _context("performance")
    power.setup(ctx)

    # Force strike
    power.update([], _pose(near_shoulders=True), 0.05)
    power.update([], _pose(near_shoulders=True), 1.60)
    power.update([], _pose(near_shoulders=False), 0.05)
    assert power.state is NinthFormState.STRIKING

    # Verify standard recoil fx is active, but grading/chromatic are NOT
    p_fx = ctx.post_fx
    assert p_fx is not None
    assert p_fx.zoom_target == 1.20
    assert p_fx.shake_amplitude == 25.0
    assert p_fx.contrast == 1.0  # untouched
    assert p_fx.saturation == 1.0  # untouched
    assert p_fx.chromatic_offset == 0  # untouched


def test_ninth_form_buffer_stability() -> None:
    """Verify that point buffers are preallocated and updated in-place without dynamic allocations."""
    power = NinthFormPower()
    ctx = _context()
    power.setup(ctx)

    # Force strike
    power.update([], _pose(near_shoulders=True), 0.05)
    power.update([], _pose(near_shoulders=True), 1.60)
    power.update([], _pose(near_shoulders=False), 0.05)
    assert power.state is NinthFormState.STRIKING

    initial_buffer = power._point_buffer
    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)

    power.draw(overlay)
    assert power._point_buffer is initial_buffer

    # Verify drawn content on overlay
    assert np.count_nonzero(overlay) > 0


def test_ninth_form_100_frame_soak_test() -> None:
    """Verify stability, state behavior, and resource safety over a 100-frame simulation."""
    tracemalloc.start()
    power = NinthFormPower()
    ctx = _context()
    power.setup(ctx)

    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    initial_buffer = power._point_buffer

    # Warm-up phase (20 frames)
    for frame in range(20):
        dt = 0.033
        if frame < 15:
            pose = _pose(near_shoulders=True)
        else:
            pose = _pose(near_shoulders=False)
        power.update([], pose, dt)
        power.draw(overlay)

    # Take baseline snapshot
    snapshot1 = tracemalloc.take_snapshot()

    # Simulate 100 frames with varying gestures
    for frame in range(100):
        dt = 0.033  # ~30fps
        # Alternate hold gestures:
        # Frames 0-45: Wrists near shoulders (charging)
        # Frame 46: Wrists release (triggering strike)
        # Frames 47-75: Striking
        # Frames 76-99: Recovering / Cooldown
        if frame < 46:
            pose = _pose(near_shoulders=True)
        elif frame == 46:
            pose = _pose(near_shoulders=False)
        else:
            pose = None

        power.update([], pose, dt)
        power.draw(overlay)

        # Confirm point buffer identity is constant (Zero-Allocation)
        assert power._point_buffer is initial_buffer

        # Basic sanity state verification
        if frame == 0:
            assert power.state is NinthFormState.CHARGING
        elif frame == 45:
            assert power.state is NinthFormState.CHARGING
            assert power._charge_timer >= 1.5
        elif frame == 46:
            assert power.state is NinthFormState.STRIKING
        elif frame == 70:
            assert power.state is NinthFormState.STRIKING
        elif frame == 76:
            assert power.state is NinthFormState.RECOVER

        # Ensure no crash/exception occurred
        assert isinstance(power.status(), dict)
        assert 0.0 <= power.cooldown_fraction() <= 1.0

    snapshot2 = tracemalloc.take_snapshot()
    tracemalloc.stop()

    # Compare snapshot difference
    stats = snapshot2.compare_to(snapshot1, "lineno")
    total_diff = sum(stat.size_diff for stat in stats)

    # Memory variation must remain strictly below 2.0 MB
    assert total_diff < 2 * 1024 * 1024

