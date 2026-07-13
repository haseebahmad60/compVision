"""Brief web-shooter muzzle flash rendered at the fingertip."""

from __future__ import annotations

import math

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect

__all__ = ["WebMuzzleEffect"]


class WebMuzzleEffect(BaseEffect):
    """Draw a compact directional snap when a web leaves the hand."""

    def __init__(
        self,
        origin: tuple[float, float],
        direction: tuple[float, float],
        radius: float = 34.0,
        lifetime: float = 0.18,
    ) -> None:
        """Create a directional muzzle effect."""
        self._origin = origin
        self._direction = direction
        self._radius = radius
        self._lifetime = lifetime
        self._age = 0.0

    def update(self, dt: float) -> None:
        """Advance the flash lifetime."""
        self._age += dt

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw an expanding ring and forward web prongs."""
        progress = min(1.0, self._age / self._lifetime)
        fade = (1.0 - progress) ** 1.5
        alpha = int(255 * fade)
        ox, oy = self._origin
        dx, dy = self._direction
        normal_x, normal_y = -dy, dx
        center = (int(ox), int(oy))
        ring_radius = max(2, int(self._radius * (0.18 + progress * 0.58)))

        cv2.circle(
            overlay_rgba,
            center,
            ring_radius,
            (135, 225, 255, max(0, alpha // 2)),
            2,
            cv2.LINE_AA,
        )
        for offset in (-0.62, 0.0, 0.62):
            start_x = ox + normal_x * offset * ring_radius * 0.45
            start_y = oy + normal_y * offset * ring_radius * 0.45
            length = self._radius * (0.7 + 0.3 * (1.0 - abs(offset)))
            end_x = start_x + dx * length + normal_x * offset * self._radius * 0.4
            end_y = start_y + dy * length + normal_y * offset * self._radius * 0.4
            cv2.line(
                overlay_rgba,
                (int(start_x), int(start_y)),
                (int(end_x), int(end_y)),
                (245, 252, 255, alpha),
                2,
                cv2.LINE_AA,
            )

        pulse = 3 + int(3 * math.sin(progress * math.pi))
        cv2.circle(overlay_rgba, center, pulse, (255, 255, 255, alpha), -1, cv2.LINE_AA)

    def finished(self) -> bool:
        """Return whether the flash has expired."""
        return self._age >= self._lifetime
