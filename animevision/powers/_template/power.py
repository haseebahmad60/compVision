"""Minimal copyable power showing the complete plugin lifecycle."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from animevision.powers.base_power import BasePower
from animevision.renderer.effects.glows import radial_glow
from animevision.utils.geometry import landmark_to_pixel

if TYPE_CHECKING:
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["TemplatePower"]

_INDEX_TIP = 8


class TemplatePower(BasePower):
    """Follow the first detected index fingertip with a configurable glow."""

    name = "template_power"
    display_name = "Template Power"
    version = "1.0.0"
    min_api = 1

    def __init__(self) -> None:
        """Create an inactive template effect."""
        super().__init__()
        self._point: tuple[int, int] | None = None

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Cache the first valid index fingertip without retaining tracker objects."""
        del pose, dt
        self._point = None
        if self.ctx is None:
            return
        for hand in hands:
            if hand.detected and len(hand.landmarks) > _INDEX_TIP:
                self._point = landmark_to_pixel(
                    hand.landmarks[_INDEX_TIP], *self.ctx.frame_size
                )
                break

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw a soft fingertip glow to the shared RGBA overlay."""
        if self._point is None:
            return
        color_value = self._config("glow_color", [80, 255, 140])
        color = tuple(int(channel) for channel in color_value)
        radial_glow(
            overlay_rgba,
            self._point,
            int(self._config("glow_radius", 28)),
            color,
            float(self._config("glow_intensity", 0.85)),
        )
