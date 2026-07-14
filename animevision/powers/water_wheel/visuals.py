"""Trigonometric, allocation-stable water ribbon and particle rendering."""

from __future__ import annotations

import math
import random
from typing import Any

import cv2
import numpy as np

from animevision.renderer.effects.glows import radial_glow

__all__ = ["WaterWheelVisuals"]


class WaterWheelVisuals:
    """Render a body-following rotating water ribbon, splashes, and mist."""

    def __init__(self, settings: dict[str, Any]) -> None:
        """Preallocate point buffers for visual rendering."""
        self._settings = settings
        self._max_segments = 36

        # Preallocate a single buffer for polylines drawing
        self._point_buffer = np.zeros((self._max_segments + 1, 1, 2), dtype=np.int32)

    def draw_charge(self, overlay: np.ndarray, origin: tuple[int, int], progress: float) -> None:
        """Draw a pulsing water bubble aura around the hands during charge phase."""
        radius = int(self.number("aura_radius") * (0.4 + progress * 0.6))
        color = self.color("water_color")
        radial_glow(overlay, origin, radius, color, 0.5 + progress * 0.45)

        # Draw a white core circle
        cv2.circle(overlay, origin, max(2, int(radius * 0.2)), (255, 255, 255, 255), -1, cv2.LINE_AA)

    def draw_ribbon(
        self,
        overlay: np.ndarray,
        center: tuple[float, float],
        radius_x: float,
        radius_y: float,
        age: float,
        particles: Any = None,
    ) -> None:
        """Draw the rotating elliptical water ribbon and spawn splash particles."""
        cx, cy = int(center[0]), int(center[1])
        h, w = overlay.shape[:2]
        if not (0 <= cx < w and 0 <= cy < h):
            return

        # 1. Fill the preallocated point buffer
        speed = 2.8  # Rotation speed in rad/sec
        for i in range(self._max_segments + 1):
            theta = i * 2.0 * math.pi / self._max_segments + age * speed
            px = int(cx + radius_x * math.cos(theta))
            py = int(cy + radius_y * math.sin(theta))
            self._point_buffer[i, 0, 0] = px
            self._point_buffer[i, 0, 1] = py

        # 2. Draw layered passes
        water_color = self.color("water_color")
        core_color = self.color("core_color")
        thick = self.number("ribbon_thickness")

        # Pass A: Blue backing glow
        cv2.polylines(overlay, [self._point_buffer], False, (*water_color, 80), int(thick * 1.8), cv2.LINE_AA)
        # Pass B: Water body
        cv2.polylines(overlay, [self._point_buffer], False, (*water_color, 210), int(thick), cv2.LINE_AA)
        # Pass C: White core
        cv2.polylines(overlay, [self._point_buffer], False, (*core_color, 255), max(1, int(thick // 3)), cv2.LINE_AA)

        # 3. Spawn splash particles at segment points
        if particles is not None:
            count = int(self.number("particles_per_frame"))
            for _ in range(count):
                idx = random.randint(0, self._max_segments)
                px = self._point_buffer[idx, 0, 0]
                py = self._point_buffer[idx, 0, 1]

                # Random velocities pointing outward/upward
                angle = random.uniform(0.0, 2.0 * math.pi)
                spd = random.uniform(60.0, 150.0)
                vx = math.cos(angle) * spd
                vy = math.sin(angle) * spd - 30.0

                particles.spawn(
                    x=px,
                    y=py,
                    vx=vx,
                    vy=vy,
                    life=self.number("particle_lifetime"),
                    color=(255, 235, 180),  # Light cyan/white BGR
                    size=self.number("particle_size"),
                    fade=True,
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
