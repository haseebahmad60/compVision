"""Cinematic web impact burst drawn at the attachment point."""

from __future__ import annotations

import math
import random

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect

__all__ = ["WebImpactEffect"]


class WebImpactEffect(BaseEffect):
    """Short-lived sticky web splash with radial strands and a shock ring."""

    def __init__(self, x: float, y: float, radius: float = 76.0, lifetime: float = 0.42) -> None:
        """Create a web impact burst."""
        self.x = x
        self.y = y
        self._radius = radius
        self._lifetime = lifetime
        self._age = 0.0
        self._done = False
        self._spokes: list[tuple[float, float, float, float]] = []
        for index in range(18):
            angle = index * math.tau / 18.0 + random.uniform(-0.14, 0.14)
            length = random.uniform(radius * 0.38, radius)
            curve = random.uniform(-10.0, 10.0)
            self._spokes.append((math.cos(angle), math.sin(angle), length, curve))

    def update(self, dt: float) -> None:
        """Advance the burst lifetime."""
        self._age += dt
        if self._age >= self._lifetime:
            self._done = True

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw the burst to the overlay."""
        if self._done:
            return
        h, w = overlay_rgba.shape[:2]
        cx, cy = int(self.x), int(self.y)
        if (
            cx < -self._radius
            or cx > w + self._radius
            or cy < -self._radius
            or cy > h + self._radius
        ):
            return

        progress = min(1.0, self._age / self._lifetime)
        alpha = int(255 * (1.0 - progress) ** 0.7)
        ring_radius = int(self._radius * (0.22 + progress * 0.78))

        cv2.circle(
            overlay_rgba,
            (cx, cy),
            ring_radius,
            (100, 205, 255, max(0, alpha // 3)),
            5,
            cv2.LINE_AA,
        )
        cv2.circle(
            overlay_rgba,
            (cx, cy),
            max(2, int(ring_radius * 0.68)),
            (220, 245, 255, max(0, alpha // 2)),
            1,
            cv2.LINE_AA,
        )
        cv2.circle(overlay_rgba, (cx, cy), 9, (255, 255, 255, alpha), -1, cv2.LINE_AA)

        for cos_a, sin_a, length, curve in self._spokes:
            end_x = self.x + cos_a * length * (0.35 + progress * 0.65)
            end_y = self.y + sin_a * length * (0.35 + progress * 0.65)
            mid_x = (self.x + end_x) * 0.5 - sin_a * curve
            mid_y = (self.y + end_y) * 0.5 + cos_a * curve
            pts = np.array(
                [
                    [int(self.x), int(self.y)],
                    [int(mid_x), int(mid_y)],
                    [int(end_x), int(end_y)],
                ],
                dtype=np.int32,
            )
            cv2.polylines(overlay_rgba, [pts], False, (245, 250, 255, alpha), 2, cv2.LINE_AA)
            cv2.circle(
                overlay_rgba, (int(end_x), int(end_y)), 2, (255, 255, 255, alpha), -1, cv2.LINE_AA
            )

    def finished(self) -> bool:
        """Return True when the impact has faded out."""
        return self._done
