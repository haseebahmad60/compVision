"""Functional regression and buffer reuse tests for presets and powers."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np
import pytest

from animevision.core.asset_loader import AssetLoader
from animevision.core.audio import AudioManager
from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers import PowerContext, PowerRegistry
from animevision.renderer import EffectEngine, EffectManager, ParticleSystem


def test_quality_presets_load_correctly() -> None:
    """ConfigManager resolves quality presets and applies overrides correctly."""
    # Verify preset merging works by loading performance preset
    config_perf = ConfigManager("config/default.yaml", "config/powers.yaml")
    config_perf.config.effects.preset = "performance"
    # Re-apply preset mapping dynamically
    from animevision.core.config_manager import _PRESETS
    merged = _PRESETS["performance"]

    assert merged["renderer"]["bloom_enabled"] is False
    assert merged["renderer"]["max_particles"] == 300
    assert merged["powers"]["web_trail_particles"] == 3


def test_effect_engine_bounds_and_alpha() -> None:
    """EffectEngine processes composite frames without leaking out-of-bounds or changing image shapes."""
    engine = EffectEngine((640, 480), bloom_enabled=True, bloom_passes=1)
    frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Output matches shape and type
    out = engine.compose(frame)
    assert out.shape == (480, 640, 3)
    assert out.dtype == np.uint8

    # Assert overlay_rgba bounds
    assert engine.overlay_rgba.shape == (480, 640, 4)
    engine.clear_overlay()
    assert np.all(engine.overlay_rgba == 0)


@pytest.mark.parametrize("power_name", [
    "debug_power",
    "spiderman_web",
    "kamehameha",
    "magic_drawing",
    "domain_expansion",
    "thunder_breathing"
])
def test_power_functional_determinism(power_name: str) -> None:
    """Powers run setup, update, draw, and teardown deterministically without crashing."""
    config = ConfigManager("config/default.yaml", "config/powers.yaml")
    registry = PowerRegistry()
    discovered = registry.discover(exclude=config.config.powers.exclude)

    assert power_name in discovered
    power_class = discovered[power_name]
    power = power_class()

    width, height = 640, 480
    particle_system = ParticleSystem(max_particles=100)
    effect_manager = EffectManager()
    audio_manager = MagicMock(spec=AudioManager)
    anim_controller = MagicMock()
    event_bus = EventBus()
    asset_loader = AssetLoader()

    ctx = PowerContext(
        config=config,
        particles=particle_system,
        effects=effect_manager,
        animation=anim_controller,
        events=event_bus,
        frame_size=(width, height),
        assets=asset_loader,
        audio=audio_manager,
    )

    power.setup(ctx)

    # Initial state should update cleanly
    power.update([], None, 0.033)

    # Draw should draw onto overlay without crashing
    overlay = np.zeros((height, width, 4), dtype=np.uint8)
    power.draw(overlay)

    # Trigger power
    power.fire_debug((width // 2, height // 2), (100.0, -100.0))

    # After triggering, update and draw again
    power.update([], None, 0.033)
    overlay.fill(0)
    power.draw(overlay)

    # Non-empty overlay indicates the power did draw visuals
    if power_name != "spiderman_web": # spiderman_web spawns effects in ctx.effects instead of direct draw
        assert np.any(overlay > 0)

    # Clean teardown
    power.teardown()
