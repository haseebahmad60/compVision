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
    keybinds: dict[str, int] = Field(default_factory=dict)
    order: list[str] = Field(default_factory=list)
    fault_threshold: int = 5


class PerformanceConfig(BaseModel):
    """Performance overlay configuration."""

    model_config = ConfigDict(extra="forbid")

    show_overlay: bool = False
    warn_stage_ms: float = 15.0


class VisionConfig(BaseModel):
    """MediaPipe tracker configuration."""

    model_config = ConfigDict(extra="forbid")

    model_complexity: int = 0
    min_detection_confidence: float = 0.6
    min_tracking_confidence: float = 0.5
    max_num_hands: int = 2
    enable_pose: bool = False
    smooth_landmarks: bool = True
    one_euro_mincutoff: float = 1.0
    one_euro_beta: float = 0.007
    one_euro_dcutoff: float = 1.0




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

    max_particles: int = 500


class AppConfig(BaseModel):
    """Top-level application configuration."""

    model_config = ConfigDict(extra="forbid")

    camera: CameraConfig = Field(default_factory=CameraConfig)
    powers: PowersConfig = Field(default_factory=PowersConfig)
    performance: PerformanceConfig = Field(default_factory=PerformanceConfig)
    vision: VisionConfig = Field(default_factory=VisionConfig)
    gestures: GestureConfig = Field(default_factory=GestureConfig)
    renderer: RendererConfig = Field(default_factory=RendererConfig)
    debug: bool = False



class ConfigManager:
    """Load ``default.yaml`` plus optional ``powers.yaml`` overrides."""

    def __init__(self, defaults_path: str, overrides_path: str | None = None) -> None:
        """Load and validate application configuration."""
        defaults = self._load_yaml(Path(defaults_path))
        merged = dict(defaults)
        if overrides_path is not None:
            overrides = self._load_yaml(Path(overrides_path))
            merged["powers"] = self._merge_dicts(merged.get("powers", {}), overrides)

        try:
            self.config = AppConfig.model_validate(merged)
        except ValidationError as exc:
            raise ConfigValidationError(str(exc)) from exc
        self._data = self.config.model_dump()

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
