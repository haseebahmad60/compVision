"""Pose activation, rendering, discovery, and configuration tests for M10a powers."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers.domain_expansion.power import DomainExpansionPower, DomainState
from animevision.powers.power_context import PowerContext
from animevision.powers.registry import PowerRegistry
from animevision.powers.thunder_breathing.power import ThunderBreathingPower, ThunderState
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


def _pose(*, arms_wide: bool = False, wrist_raised: bool = False) -> PoseResult:
    landmarks = [Landmark(0.5, 0.6, 0.0) for _ in range(33)]
    landmarks[11] = Landmark(0.42, 0.46, 0.0)
    landmarks[12] = Landmark(0.58, 0.46, 0.0)
    landmarks[15] = Landmark(0.37, 0.62, 0.0)
    landmarks[16] = Landmark(0.63, 0.62, 0.0)
    if arms_wide:
        landmarks[15] = Landmark(0.08, 0.46, 0.0)
        landmarks[16] = Landmark(0.92, 0.46, 0.0)
    if wrist_raised:
        landmarks[15] = Landmark(0.32, 0.20, 0.0)
    return PoseResult(landmarks=landmarks, detected=True)


def test_domain_expansion_pose_state_machine_and_rendering() -> None:
    """An arms-wide hold opens a full-frame domain and then recovers."""
    power = DomainExpansionPower()
    power.setup(_context())

    power.update([], _pose(arms_wide=True), 0.01)
    assert power.state is DomainState.HOLDING
    power.update([], _pose(arms_wide=True), 0.86)
    assert power.state is DomainState.ACTIVE

    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    power.draw(overlay)
    assert np.count_nonzero(overlay[:, :, 3]) > overlay.shape[0] * overlay.shape[1] // 2

    power.update([], None, 2.81)
    assert power.state is DomainState.RECOVER
    power.update([], None, 0.66)
    assert power.state is DomainState.IDLE


def test_thunder_breathing_pose_state_machine_and_stable_rendering() -> None:
    """A raised wrist charges and releases reusable layered lightning geometry."""
    power = ThunderBreathingPower()
    power.setup(_context())

    power.update([], _pose(wrist_raised=True), 0.01)
    assert power.state is ThunderState.CHARGING
    power.update([], _pose(wrist_raised=True), 0.71)
    assert power.state is ThunderState.STRIKING

    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    assert power._visuals is not None
    point_buffer = power._visuals._point_buffers
    power.draw(overlay)
    power.draw(overlay)
    assert power._visuals._point_buffers is point_buffer
    assert np.count_nonzero(overlay[:, :, 3]) > 1000

    power.update([], None, 0.59)
    assert power.state is ThunderState.RECOVER
    power.update([], None, 0.49)
    assert power.state is ThunderState.IDLE


def test_pose_powers_are_discovered_enabled_and_bound() -> None:
    """Both restored plugins appear in discovery and occupy selector slots five and six."""
    discovered = PowerRegistry().discover()
    config = ConfigManager("config/default.yaml", "config/powers.yaml").config.powers

    assert discovered["domain_expansion"] is DomainExpansionPower
    assert discovered["thunder_breathing"] is ThunderBreathingPower
    assert "domain_expansion" in config.enabled
    assert "thunder_breathing" in config.enabled
    assert config.keybinds[53] == "domain_expansion"
    assert config.keybinds[54] == "thunder_breathing"


def test_thunder_breathing_hysteresis() -> None:
    """Hysteresis allows short tracking losses without immediately resetting the charge."""
    power = ThunderBreathingPower()
    power.setup(_context())

    # Start charging
    power.update([], _pose(wrist_raised=True), 0.01)
    assert power.state is ThunderState.CHARGING

    # Drop tracking for 0.05s (below 0.15s limit)
    power.update([], None, 0.05)
    assert power.state is ThunderState.CHARGING

    # Restore tracking
    power.update([], _pose(wrist_raised=True), 0.01)
    assert power.state is ThunderState.CHARGING

    # Drop tracking for 0.20s (exceeds 0.15s limit)
    power.update([], None, 0.20)
    assert power.state is ThunderState.IDLE


def test_thunder_breathing_variant_selection() -> None:
    """Variants are determined correctly based on charge duration and pose landmarks."""
    power = ThunderBreathingPower()
    power.setup(_context())

    # 1. Thunderclap (short charge)
    assert power._get_selected_variant(0.4, None) == "thunderclap"

    # 2. Sixfold (longer charge, normal pose)
    assert power._get_selected_variant(0.8, None) == "sixfold"

    # 3. Eightfold (both wrists raised)
    pose_both_wrists = _pose()
    # Raise both wrists (Y coords below shoulder Y)
    pose_both_wrists.landmarks[15] = Landmark(0.32, 0.20, 0.0) # left wrist
    pose_both_wrists.landmarks[16] = Landmark(0.68, 0.20, 0.0) # right wrist
    assert power._get_selected_variant(1.5, pose_both_wrists) == "eightfold"

    # 4. Godspeed (forward lean)
    pose_lean = _pose()
    # Bring nose close to shoulder midpoint
    pose_lean.landmarks[0] = Landmark(0.5, 0.47, 0.0) # nose
    assert power._get_selected_variant(1.5, pose_lean) == "godspeed"
