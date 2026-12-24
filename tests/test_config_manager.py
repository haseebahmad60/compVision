"""Tests for Pydantic-backed configuration loading."""

from __future__ import annotations

import pytest

from animevision.core.config_manager import ConfigManager, ConfigValidationError


def test_get_returns_defaults_from_yaml() -> None:
    """ConfigManager reads default configuration values."""
    config = ConfigManager("config/default.yaml", "config/powers.yaml")

    assert config.get("camera.width") == 960
    assert config.get("camera.mirror") is True
    assert config.get("gestures.stability_frames") == 3
    assert config.get("powers.exclude") == ["_template"]
    assert config.get("powers.web_muzzle_radius") == 34.0
    assert config.get("renderer.bloom_enabled") is False
    assert config.get("renderer.bloom_downsample") == 4
    assert config.get("powers.kamehameha.charge_duration") == 1.35
    assert config.get("powers.magic_drawing.drawing_thickness") == 7
    assert config.get("missing.value", "fallback") == "fallback"


def test_overrides_path_merges_into_powers(tmp_path) -> None:
    """Top-level powers.yaml style overrides merge into the powers section."""
    defaults = tmp_path / "default.yaml"
    overrides = tmp_path / "powers.yaml"
    defaults.write_text("camera: {width: 320}\npowers: {enabled: []}\n", encoding="utf-8")
    overrides.write_text("enabled: [demo]\nfault_threshold: 2\n", encoding="utf-8")

    config = ConfigManager(str(defaults), str(overrides))

    assert config.get("powers.enabled") == ["demo"]
    assert config.get("powers.fault_threshold") == 2


def test_invalid_config_raises_located_error(tmp_path) -> None:
    """Bad config types fail fast through Pydantic validation."""
    defaults = tmp_path / "default.yaml"
    defaults.write_text("camera: {fps: thirty}\n", encoding="utf-8")

    with pytest.raises(ConfigValidationError) as exc_info:
        ConfigManager(str(defaults))

    assert "camera.fps" in str(exc_info.value) or "fps" in str(exc_info.value)
