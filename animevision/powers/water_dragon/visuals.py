"""Procedural undulating water dragon visuals using preallocated point buffers."""

from __future__ import annotations

import math
import random
from typing import Any

import cv2
import numpy as np

from animevision.renderer.effects.glows import radial_glow

__all__ = ["WaterDragonVisuals"]


class WaterDragonVisuals:
    """Render an undulating water dragon ribbon and glowing head."""

    def __init__(self, settings: dict[str, Any]) -> None:
        """Preallocate point buffers for the dragon body spline."""
        self._settings = settings
        self._dragon_segments = int(settings.get("dragon_segments", 40))

        # Preallocate a single buffer for polylines drawing
        self._point_buffer = np.zeros((self._dragon_segments, 1, 2), dtype=np.int32)

    def draw_charge(self, overlay: np.ndarray, origin: tuple[int, int], progress: float) -> None:
        """Draw concentrated swirling water aura at the chest during charge phase."""
        radius = int(45.0 * (0.4 + progress * 0.8))
        water_color = self.color("water_color")
        radial_glow(overlay, origin, radius, water_color, 0.5 + progress * 0.4)

    def draw_dragon(
        self,
        overlay: np.ndarray,
        start: tuple[float, float],
        direction: tuple[float, float],
        age: float,
        particles: Any = None,
    ) -> None:
        """Draw the propagating undulating water dragon body, head, and particles."""
        sx, sy = start
        ndx, ndy = direction
        h, w = overlay.shape[:2]

        max_dist = float(self._settings.get("dragon_speed", 1200.0)) * age
        head_x = sx + ndx * max_dist
        head_y = sy + ndy * max_dist

        # Orthogonal normal vector for wave displacement
        nx, ny = -ndy, ndx
        amp = float(self._settings.get("wave_amplitude", 28.0))
        freq = float(self._settings.get("wave_frequency", 0.4))

        # Determine how many segments are actually visible/on screen
        for i in range(self._dragon_segments):
            t = i / max(1, self._dragon_segments - 1)
            # Linearly interpolate position from start to head
            curr_x = sx + (head_x - sx) * t
            curr_y = sy + (head_y - sy) * t

            # Sine wave offset propagating backwards from the head
            wave_val = t * freq * 2.0 * math.pi - age * 12.0
            offset = amp * math.sin(wave_val) * (0.3 + 0.7 * t)  # Taper off near the tail

            px = int(curr_x + nx * offset)
            py = int(curr_y + ny * offset)
            self._point_buffer[i, 0, 0] = px
            self._point_buffer[i, 0, 1] = py

        # Draw layered passes for the undulating body
        water_color = self.color("water_color")
        core_color = self.color("core_color")
        thick = float(self._settings.get("dragon_thickness", 18.0))

        # Pass A: Glow backing
        cv2.polylines(overlay, [self._point_buffer], False, (*water_color, 80), int(thick * 1.8), cv2.LINE_AA)
        # Pass B: Dragon body
        cv2.polylines(overlay, [self._point_buffer], False, (*water_color, 200), int(thick), cv2.LINE_AA)
        # Pass C: White core line
        cv2.polylines(overlay, [self._point_buffer], False, (*core_color, 255), max(1, int(thick // 3.5)), cv2.LINE_AA)

        # Draw the glowing dragon head
        hx, hy = int(head_x), int(head_y)
        if 0 <= hx < w and 0 <= hy < h:
            radial_glow(overlay, (hx, hy), int(thick * 2.8), water_color, 0.8)
            angle = math.degrees(math.atan2(ndy, ndx))
            axes = (
                int(thick * float(self._settings.get("head_length_scale", 2.2))),
                int(thick * float(self._settings.get("head_height_scale", 1.35))),
            )
            cv2.ellipse(overlay, (hx, hy), axes, angle, 0, 360, (*water_color, 230), -1, cv2.LINE_AA)
            cv2.ellipse(overlay, (hx, hy), axes, angle, 0, 360, (*core_color, 245), 3, cv2.LINE_AA)
            eye_x = int(hx + ndx * thick * 0.7 + nx * thick * 0.5)
            eye_y = int(hy + ndy * thick * 0.7 + ny * thick * 0.5)
            cv2.circle(overlay, (eye_x, eye_y), max(2, int(thick * 0.18)), (0, 220, 255, 255), -1, cv2.LINE_AA)
            for sign in (-1.0, 1.0):
                horn_start = (int(hx - ndx * thick * 0.6), int(hy - ndy * thick * 0.6))
                horn_end = (
                    int(horn_start[0] - ndx * thick + nx * thick * sign),
                    int(horn_start[1] - ndy * thick + ny * thick * sign),
                )
                cv2.line(overlay, horn_start, horn_end, (*core_color, 220), 3, cv2.LINE_AA)

        # Spawn splashes at the head and along the body
        if particles is not None:
            count = int(self._settings.get("particles_per_frame", 6))
            for _ in range(count):
                # Pick a random segment index, with bias towards the head
                idx = int(self._dragon_segments * (random.uniform(0.0, 1.0) ** 0.5))
                idx = max(0, min(self._dragon_segments - 1, idx))
                px = self._point_buffer[idx, 0, 0]
                py = self._point_buffer[idx, 0, 1]

                # Velocity points outward and backward
                angle = random.uniform(0.0, 2.0 * math.pi)
                spd = random.uniform(60.0, 140.0)
                vx = math.cos(angle) * spd - ndx * 50.0
                vy = math.sin(angle) * spd - ndy * 50.0

                particles.spawn(
                    x=px,
                    y=py,
                    vx=vx,
                    vy=vy,
                    life=float(self._settings.get("particle_lifetime", 0.50)),
                    color=(255, 235, 180),  # Light cyan/white BGR
                    size=float(self._settings.get("particle_size", 4.0)),
                    fade=True,
                )

    def color(self, name: str) -> tuple[int, int, int]:
        """Return a BGR visual setting."""
        value = self._settings.get(name, [255, 255, 255])
        if isinstance(value, list) and len(value) == 3:
            return tuple(int(max(0, min(255, channel))) for channel in value)
        return 255, 255, 255
