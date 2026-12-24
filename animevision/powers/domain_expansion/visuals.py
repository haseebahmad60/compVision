"""Full-screen domain tint, shockwave, and rune geometry."""

from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np

from animevision.renderer.effects.glows import radial_glow

__all__ = ["DomainVisuals"]


class DomainVisuals:
    """Render an expanding full-frame domain with bounded geometry."""

    def __init__(self, settings: dict[str, Any]) -> None:
        """Store plugin-owned visual settings."""
        self._settings = settings

    def charging(
        self, overlay: np.ndarray, center: tuple[int, int], progress: float
    ) -> None:
        """Draw the compact energy seal while the activation pose is held."""
        color = self.color("energy_color")
        radius = max(8, int(90 * progress))
        radial_glow(overlay, center, radius, color, 0.35 + progress * 0.6)
        cv2.circle(overlay, center, radius, (*color, int(220 * progress)), 2, cv2.LINE_AA)

    def active(self, overlay: np.ndarray, center: tuple[int, int], age: float) -> None:
        """Draw the tint, shockwaves, rotating seal, and central energy core."""
        height, width = overlay.shape[:2]
        tint = self.color("tint_color")
        cv2.rectangle(
            overlay,
            (0, 0),
            (width, height),
            (*tint, int(self.number("tint_alpha"))),
            -1,
        )
        energy = self.color("energy_color")
        core = self.color("core_color")
        max_radius = math.hypot(width, height)
        wave_speed = self.number("wave_speed")
        for index in range(max(1, int(self.number("ring_count")))):
            radius = int((age * wave_speed + index * max_radius / 6.0) % max_radius)
            alpha = int(210 * (1.0 - radius / max_radius))
            cv2.circle(
                overlay,
                center,
                max(1, radius),
                (*energy, alpha),
                max(1, int(self.number("line_thickness"))),
                cv2.LINE_AA,
            )
        spoke_count = max(1, int(self.number("spoke_count")))
        phase = age * 0.7
        for index in range(spoke_count):
            angle = phase + index * math.tau / spoke_count
            end = (
                int(center[0] + math.cos(angle) * max_radius),
                int(center[1] + math.sin(angle) * max_radius),
            )
            cv2.line(overlay, center, end, (*energy, 48), 1, cv2.LINE_AA)
        radial_glow(overlay, center, 72, core, 0.9)

    def recovery(self, overlay: np.ndarray, center: tuple[int, int], fade: float) -> None:
        """Collapse the domain into a fading core."""
        radial_glow(
            overlay,
            center,
            max(1, int(90 * max(0.0, fade))),
            self.color("energy_color"),
            max(0.0, min(1.0, fade)),
        )

    def number(self, name: str) -> float:
        """Return a numeric visual setting."""
        value = self._settings.get(name, 0.0)
        return float(value) if isinstance(value, int | float) else 0.0

    def color(self, name: str) -> tuple[int, int, int]:
        """Return a clamped BGR visual setting."""
        value = self._settings.get(name, [255, 255, 255])
        if isinstance(value, list) and len(value) == 3:
            return tuple(int(max(0, min(255, channel))) for channel in value)
        return 255, 255, 255
