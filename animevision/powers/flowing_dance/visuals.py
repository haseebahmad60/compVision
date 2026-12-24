"""Decaying persistent water trail visualizer using allocation-stable drawing."""

from __future__ import annotations

import random
from typing import Any

import cv2
import numpy as np

__all__ = ["FlowingDanceVisuals"]


class FlowingDanceVisuals:
    """Render a persistent curved water trail that decays over time."""

    def __init__(self, settings: dict[str, Any]) -> None:
        """Preallocate point buffers for visual rendering."""
        self._settings = settings
        self._max_trail_length = int(settings.get("max_trail_length", 60))

        # Preallocated buffer to comply with memory stability rules
        self._point_buffer = np.zeros((self._max_trail_length, 1, 2), dtype=np.int32)

    def draw_trail(
        self,
        overlay: np.ndarray,
        points: list[tuple[float, float]],
        particles: Any = None,
    ) -> None:
        """Draw the fading, tapered curved trail and emit water particles."""
        num_points = len(points)
        if num_points < 2:
            return

        # 1. Fill the preallocated point buffer for tracking/debugging
        limit = min(num_points, self._max_trail_length)
        for i in range(limit):
            self._point_buffer[i, 0, 0] = int(points[i][0])
            self._point_buffer[i, 0, 1] = int(points[i][1])

        # 2. Draw tapered, fading segments
        water_color = self.color("water_color")
        core_color = self.color("core_color")
        base_thick = float(self._settings.get("trail_thickness", 16.0))

        for i in range(limit - 1):
            p1 = (self._point_buffer[i, 0, 0], self._point_buffer[i, 0, 1])
            p2 = (self._point_buffer[i + 1, 0, 0], self._point_buffer[i + 1, 0, 1])

            # Normalized position along the trail (0.0 at tail/oldest, 1.0 at head/newest)
            t = (i + 1) / limit
            thick = max(1, int(base_thick * t))

            # Layer A: backing glow
            cv2.line(overlay, p1, p2, (*water_color, int(80 * t)), int(thick * 1.8), cv2.LINE_AA)
            # Layer B: main body
            cv2.line(overlay, p1, p2, (*water_color, int(200 * t)), thick, cv2.LINE_AA)
            # Layer C: white core
            cv2.line(overlay, p1, p2, (*core_color, int(255 * t)), max(1, int(thick // 3.5)), cv2.LINE_AA)

        # 3. Spawn particles at the head (newest point)
        if particles is not None:
            count = int(self._settings.get("particles_per_frame", 3))
            hx, hy = self._point_buffer[limit - 1, 0, 0], self._point_buffer[limit - 1, 0, 1]
            for _ in range(count):
                vx = random.uniform(-40.0, 40.0)
                vy = random.uniform(-40.0, 40.0) - 20.0

                particles.spawn(
                    x=hx,
                    y=hy,
                    vx=vx,
                    vy=vy,
                    life=float(self._settings.get("particle_lifetime", 0.40)),
                    color=(255, 235, 180),  # Light cyan/white BGR
                    size=float(self._settings.get("particle_size", 3.5)),
                    fade=True,
                )

    def color(self, name: str) -> tuple[int, int, int]:
        """Return a BGR visual setting."""
        value = self._settings.get(name, [255, 255, 255])
        if isinstance(value, list) and len(value) == 3:
            return tuple(int(max(0, min(255, channel))) for channel in value)
        return 255, 255, 255
