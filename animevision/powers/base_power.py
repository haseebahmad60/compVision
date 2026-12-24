"""Base abstract class for all visual abilities."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["BasePower", "ENGINE_API_VERSION"]

ENGINE_API_VERSION: int = 1


class BasePower(ABC):
    """Base interface that all custom powers must implement."""

    name: str = "base"
    display_name: str = "Base Power"
    version: str = "0.1.0"
    min_api: int = 1
    needs_hands: bool = True
    needs_pose: bool = False

    def __init__(self) -> None:
        """Create the power."""
        self.ctx: PowerContext | None = None

    def setup(self, ctx: PowerContext) -> None:
        """Called once when the power becomes active.

        Args:
            ctx: The shared PowerContext context object.
        """
        self.ctx = ctx

    def teardown(self) -> None:
        """Called when the power is deactivated or switched away."""
        self.ctx = None

    @abstractmethod
    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance time-driven physics or event checking.

        Args:
            hands: List of detected hands.
            pose: Latest detected pose tracking result.
            dt: Elapsed time since the last frame in seconds.
        """
        pass

    def draw(self, overlay_rgba: np.ndarray) -> None:  # noqa: B027
        """Render custom shapes/lines onto the visual effects overlay.

        Args:
            overlay_rgba: Preallocated (height, width, 4) numpy canvas.
        """
        pass

    def get_screen_offset(self) -> tuple[float, float]:
        """Return the current screen offset (dx, dy) for camera swing/shake.

        Returns:
            A tuple of (offset_x, offset_y) in pixels.
        """
        return 0.0, 0.0

    def status(self) -> dict[str, Any]:
        """Return compact, read-only state for the HUD."""
        return {}

    def _config(self, name: str, default: Any) -> Any:
        """Read a setting from this plugin's namespaced YAML configuration."""
        if self.ctx is None:
            return default
        key = f"powers.{self.name}"
        if name:
            key = f"{key}.{name}"
        return self.ctx.config.get(key, default)
