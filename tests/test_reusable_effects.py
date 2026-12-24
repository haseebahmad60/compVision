"""Tests for PortalEffect, RingEffect, ParticleTrailEffect, and visual presets."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager, PortalConfig
from animevision.renderer.effects.particle_trail import ParticleTrailEffect
from animevision.renderer.effects.portal import PortalEffect, RingEffect
from animevision.renderer.particles import ParticleSystem


def test_preset_config_loading() -> None:
    """ConfigManager correctly loads effects and portal configs, allowing preset overrides."""
    # Load defaults
    cfg = ConfigManager("config/default.yaml")
    assert cfg.config.effects.preset in ("minimal", "anime", "cinematic")
    assert cfg.config.effects.portal.radius == 70.0

    # Test loading with overrides
    cfg_override = ConfigManager("config/default.yaml", "config/powers.yaml")
    assert cfg_override.config.effects.preset == "performance"
    assert cfg_override.config.effects.portal.radius == 70.0


def test_ring_effect_rotation() -> None:
    """RingEffect angle updates correctly over time."""
    ring = RingEffect(radius=50.0, color=(255, 255, 255), speed=2.0)
    assert ring.angle == 0.0
    ring.update(0.5)
    assert ring.angle == 1.0


def test_portal_effect_lifecycle_and_fade() -> None:
    """PortalEffect handles fade_in, active status, stop triggering fade_out, and final completion."""
    particles = MagicMock(spec=ParticleSystem)
    config = PortalConfig(
        radius=50.0, glow_strength=100.0, particles_per_frame=2, smoothing_beta=0.05, lifetime=2.0
    )

    # Instantiate
    portal = PortalEffect(x=100.0, y=100.0, particles=particles, config=config, preset="cinematic")
    assert portal._state == "FADE_IN"
    assert portal._fade_progress == 0.0
    assert not portal.finished()

    # Update to fade in
    portal.update(0.1)
    assert portal._state == "FADE_IN"
    assert portal._fade_progress > 0.0

    portal.update(0.3)
    assert portal._state == "ACTIVE"
    assert portal._fade_progress == 1.0

    # Auto-fade out due to lifetime (dt exceeding config.lifetime = 2.0)
    portal.update(2.1)
    assert portal._state == "FADE_OUT"

    # Reset state to active to test manual stop
    portal._state = "ACTIVE"
    portal._fade_progress = 1.0
    portal.stop()
    assert portal._state == "FADE_OUT"

    # Advance until finished
    portal.update(0.5)
    assert portal._fade_progress == 0.0
    assert portal.finished()


def test_trail_point_expiry() -> None:
    """ParticleTrailEffect ages points and removes them once they exceed the configured lifetime."""
    particles = MagicMock(spec=ParticleSystem)
    trail = ParticleTrailEffect(particles=particles, preset="minimal", thickness=3, lifetime=0.3)

    # Add points
    trail.add_point(10.0, 10.0)
    trail.add_point(20.0, 20.0)
    assert len(trail.points) == 2

    # Update slightly within lifetime
    trail.update(0.1)
    assert len(trail.points) == 2
    assert trail.points[0][2] == 0.1  # age is 0.1s

    # Update past lifetime
    trail.update(0.25)  # cumulative age is 0.35s > 0.3s
    assert len(trail.points) == 0


def test_effects_draw_no_crash() -> None:
    """Effects draw onto the RGBA canvas without throwing exceptions."""
    particles = MagicMock(spec=ParticleSystem)
    config = PortalConfig()
    canvas = np.zeros((480, 640, 4), dtype=np.uint8)

    portal = PortalEffect(x=100.0, y=100.0, particles=particles, config=config, preset="cinematic")
    portal.update(0.5)
    portal.draw(canvas)  # should run without errors

    trail = ParticleTrailEffect(particles=particles, preset="cinematic")
    trail.add_point(100.0, 100.0)
    trail.add_point(120.0, 120.0)
    trail.update(0.033)
    trail.draw(canvas)  # should run without errors
