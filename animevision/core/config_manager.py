"""YAML configuration loader with Pydantic v2 validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

__all__ = [
    "AppConfig",
    "CameraConfig",
    "ConfigManager",
    "ConfigValidationError",
    "GestureConfig",
    "PerformanceConfig",
    "RecordingConfig",
    "UiConfig",
    "PowersConfig",
    "VisionConfig",
]


class ConfigValidationError(ValueError):
    """Raised when committed YAML fails schema validation."""


class CameraConfig(BaseModel):
    """Camera-related configuration."""

    model_config = ConfigDict(extra="forbid")

    index: int = 0
    width: int = 1280
    height: int = 720
    fps: int = 30
    mirror: bool = True


class PowersConfig(BaseModel):
    """Power registry configuration reserved for M5+."""

    model_config = ConfigDict(extra="forbid")

    enabled: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=lambda: ["_template"])
    keybinds: dict[int, str] = Field(default_factory=dict)
    order: list[str] = Field(default_factory=list)
    fault_threshold: int = 5

    # M5E Visual Polish configurations
    web_projectile_speed: float = 1900.0
    web_trail_particles: int = 9
    web_strand_count: int = 5
    web_thickness: int = 3
    web_glow_radius: int = 22
    web_lifetime: float = 1.2
    web_motion_boost: float = 0.35
    web_max_motion_boost: float = 650.0
    web_muzzle_radius: float = 34.0
    web_impact_radius: float = 92.0


class PerformanceConfig(BaseModel):
    """Performance overlay configuration."""

    model_config = ConfigDict(extra="forbid")

    show_overlay: bool = False
    warn_stage_ms: float = 15.0
    key_poll_ms: int = Field(default=1, ge=1, le=30)


class RecordingConfig(BaseModel):
    """M9 video, GIF, and screenshot export settings."""

    model_config = ConfigDict(extra="forbid")

    video_fps: int = Field(default=30, ge=1, le=120)
    video_codec: str = Field(default="mp4v", min_length=4, max_length=4)
    gif_fps: int = Field(default=12, ge=1, le=30)
    gif_duration_s: float = Field(default=4.0, gt=0.0, le=12.0)
    gif_max_width: int = Field(default=640, ge=160, le=1920)


class UiConfig(BaseModel):
    """M9 interaction and overlay presentation settings."""

    model_config = ConfigDict(extra="forbid")

    selector_timeout_s: float = Field(default=2.4, gt=0.0, le=10.0)
    notice_timeout_s: float = Field(default=2.8, gt=0.0, le=10.0)
    help_opacity: float = Field(default=0.82, ge=0.0, le=1.0)


class VisionConfig(BaseModel):
    """MediaPipe tracker configuration."""

    model_config = ConfigDict(extra="forbid")

    model_complexity: int = 1
    min_detection_confidence: float = 0.6
    min_tracking_confidence: float = 0.7
    max_num_hands: int = 2
    enable_pose: bool = False
    smooth_landmarks: bool = True
    one_euro_mincutoff: float = 0.65
    one_euro_beta: float = 0.035
    one_euro_dcutoff: float = 1.2
    async_tracking: bool = True


class GestureConfig(BaseModel):
    """M3 gesture-recognition thresholds."""

    model_config = ConfigDict(extra="forbid")

    min_hand_confidence: float = 0.45
    min_gesture_confidence: float = 0.7
    stability_frames: int = 3
    thumb_up_min_vertical_delta: float = 0.06
    finger_extension_ratio: float = 0.82
    thumb_extension_ratio: float = 0.70
    thumb_direction_tolerance: float = -0.15
    debounce_window: int = 5
    enable_closed_fist: bool = False


class RendererConfig(BaseModel):
    """M4 visual rendering settings."""

    model_config = ConfigDict(extra="forbid")

    max_particles: int = 900
    bloom_enabled: bool = True
    bloom_strength: float = 0.75
    bloom_passes: int = Field(default=2, ge=1, le=3)
    bloom_downsample: int = Field(default=4, ge=2, le=8)


class PortalConfig(BaseModel):
    """Portal-specific parameters."""

    model_config = ConfigDict(extra="forbid")

    radius: float = 70.0
    glow_strength: float = 120.0
    particles_per_frame: int = 3
    smoothing_beta: float = 0.05
    lifetime: float = 5.0


class EffectsConfig(BaseModel):
    """Configuration for reusable visual effects."""

    model_config = ConfigDict(extra="forbid")

    preset: str = "cinematic"
    portal: PortalConfig = Field(default_factory=PortalConfig)


class AppConfig(BaseModel):
    """Top-level application configuration."""

    model_config = ConfigDict(extra="forbid")

    camera: CameraConfig = Field(default_factory=CameraConfig)
    powers: PowersConfig = Field(default_factory=PowersConfig)
    performance: PerformanceConfig = Field(default_factory=PerformanceConfig)
    recording: RecordingConfig = Field(default_factory=RecordingConfig)
    ui: UiConfig = Field(default_factory=UiConfig)
    vision: VisionConfig = Field(default_factory=VisionConfig)
    gestures: GestureConfig = Field(default_factory=GestureConfig)
    renderer: RendererConfig = Field(default_factory=RendererConfig)
    effects: EffectsConfig = Field(default_factory=EffectsConfig)
    debug: bool = False


_PRESETS: dict[str, dict[str, Any]] = {
    "performance": {
        "renderer": {
            "bloom_enabled": False,
            "max_particles": 300,
        },
        "powers": {
            "web_trail_particles": 3,
            "web_strand_count": 2,
            "web_thickness": 2,
        },
    },
    "balanced": {
        "renderer": {
            "bloom_enabled": True,
            "bloom_passes": 1,
            "bloom_downsample": 4,
            "max_particles": 600,
        },
        "powers": {
            "web_trail_particles": 6,
            "web_strand_count": 4,
            "web_thickness": 3,
        },
    },
    "cinematic": {
        "renderer": {
            "bloom_enabled": True,
            "bloom_passes": 2,
            "bloom_downsample": 4,
            "max_particles": 900,
        },
        "powers": {
            "web_trail_particles": 9,
            "web_strand_count": 5,
            "web_thickness": 3,
        },
    },
}


class ConfigManager:
    """Load ``default.yaml`` plus optional ``powers.yaml`` overrides."""

    def __init__(self, defaults_path: str, overrides_path: str | None = None) -> None:
        """Load and validate application configuration."""
        defaults = self._load_yaml(Path(defaults_path))
        merged = dict(defaults)

        # Read the preset name. Precedence: overrides > defaults
        preset_name = "cinematic"
        overrides: dict[str, Any] = {}
        if overrides_path is not None:
            overrides = dict(self._load_yaml(Path(overrides_path)))
            preset_name = overrides.get("effects", {}).get("preset", defaults.get("effects", {}).get("preset", "cinematic"))
        else:
            preset_name = defaults.get("effects", {}).get("preset", "cinematic")

        # Merge preset defaults
        if preset_name in _PRESETS:
            merged = self._merge_dicts(merged, _PRESETS[preset_name])

        # Merge overrides on top
        if overrides_path is not None:
            if "effects" in overrides:
                merged["effects"] = self._merge_dicts(
                    merged.get("effects", {}), overrides.pop("effects")
                )
            merged["powers"] = self._merge_dicts(merged.get("powers", {}), overrides)

        try:
            self.config = AppConfig.model_validate(merged)
        except ValidationError as exc:
            raise ConfigValidationError(str(exc)) from exc
        self._data = self.config.model_dump()
        self._merge_power_configs(self._data["powers"])

    def get(self, dotted_key: str, default: Any = None) -> Any:
        """Return a config value by dotted key, or ``default`` if absent."""
        value: Any = self._data
        for part in dotted_key.split("."):
            if not isinstance(value, dict) or part not in value:
                return default
            value = value[part]
        return value

    @staticmethod
    def _load_yaml(path: Path) -> dict[str, Any]:
        if not path.exists():
            raise FileNotFoundError(path)
        with path.open("r", encoding="utf-8") as file:
            loaded = yaml.safe_load(file) or {}
        if not isinstance(loaded, dict):
            raise ConfigValidationError(f"{path} must contain a YAML mapping")
        return loaded

    @classmethod
    def _merge_dicts(cls, base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
        merged = dict(base)
        for key, value in overrides.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = cls._merge_dicts(merged[key], value)
            else:
                merged[key] = value
        return merged

    def _merge_power_configs(self, powers: dict[str, Any]) -> None:
        """Merge relaxed plugin-owned YAML under ``powers.<folder>``.

        Engine configuration remains strictly validated by Pydantic. Power
        settings deliberately stay plugin-owned so adding a folder never
        requires changing the core schema.
        """
        powers_dir = Path(__file__).resolve().parents[1] / "powers"
        if not powers_dir.exists():
            return
        for path in powers_dir.glob("*/config.yaml"):
            settings = self._load_yaml(path)
            name = path.parent.name
            current = powers.get(name, {})
            if not isinstance(current, dict):
                current = {}
            powers[name] = self._merge_dicts(current, settings)
