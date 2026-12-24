"""3D funnel-shaped water vortex visualizer using allocation-stable point buffers."""

from __future__ import annotations

import math
import random
from typing import Any

import cv2
import numpy as np

from animevision.renderer.effects.glows import radial_glow

__all__ = ["WhirlpoolVisuals"]


class WhirlpoolVisuals:
    """Render a 3D-funnel water vortex, splashes, and mist."""

    def __init__(self, settings: dict[str, Any]) -> None:
        """Preallocate point buffers for each layer of the vortex."""
        self._settings = settings
        self._ring_count = int(settings.get("ring_count", 5))
        self._ring_segments = int(settings.get("ring_segments", 24))

        # Preallocate NumPy buffers for drawing polylines without allocations
        self._point_buffers = [
            np.zeros((self._ring_segments + 1, 1, 2), dtype=np.int32)
            for _ in range(self._ring_count)
        ]

    def draw_charge(self, overlay: np.ndarray, origin: tuple[int, int], progress: float) -> None:
        """Draw a swirling charged ring around hand midpoint during charge phase."""
        radius = int(float(self._settings.get("vortex_base_radius", 40.0)) * (0.5 + progress * 0.7))
        water_color = self.color("water_color")
        radial_glow(overlay, origin, radius, water_color, 0.45 + progress * 0.4)

    def draw_vortex(
        self,
        overlay: np.ndarray,
        center: tuple[float, float],
        age: float,
        particles: Any = None,
    ) -> None:
        """Draw the 3D water vortex funnel and spawn splash particles."""
        cx, cy = int(center[0]), int(center[1])
        h, w = overlay.shape[:2]
        if not (0 <= cx < w and 0 <= cy < h):
            return

        base_radius = float(self._settings.get("vortex_base_radius", 40.0))
        growth = float(self._settings.get("vortex_growth_factor", 1.6))
        height_step = float(self._settings.get("vortex_height_step", 32.0))
        water_color = self.color("water_color")
        core_color = self.color("core_color")

        speed = 4.2  # Rotation speed in rad/sec

        # Draw rings from bottom (small, low y) to top (large, high y)
        for ring_idx in range(self._ring_count):
            buf = self._point_buffers[ring_idx]

            # Funnel shapes: higher rings are wider and placed higher up (lower screen Y coord)
            scale = 1.0 + ring_idx * (growth - 1.0) / max(1, self._ring_count - 1)
            rx = base_radius * scale
            ry = base_radius * 0.4 * scale  # Elliptical aspect ratio

            # Offset y upwards
            ry_offset = -int(ring_idx * height_step)
            rcy = cy + ry_offset

            # Rotate each ring with an phase offset to create a spiral twist
            phase_offset = ring_idx * 0.4

            for i in range(self._ring_segments + 1):
                theta = i * 2.0 * math.pi / self._ring_segments + age * speed + phase_offset
                px = int(cx + rx * math.cos(theta))
                py = int(rcy + ry * math.sin(theta))
                buf[i, 0, 0] = px
                buf[i, 0, 1] = py

            # Draw layered passes
            thick = 12.0 - ring_idx * 1.5
            thick = max(4.0, thick)

            # Pass A: Glow backing
            cv2.polylines(overlay, [buf], False, (*water_color, 70), int(thick * 1.8), cv2.LINE_AA)
            # Pass B: Water body
            cv2.polylines(overlay, [buf], False, (*water_color, 190), int(thick), cv2.LINE_AA)
            # Pass C: Core line
            cv2.polylines(overlay, [buf], False, (*core_color, 255), max(1, int(thick // 3)), cv2.LINE_AA)

        # Spawn splash particles from the top ring
        if particles is not None:
            top_buf = self._point_buffers[-1]
            count = int(self._settings.get("particles_per_frame", 7))
            for _ in range(count):
                idx = random.randint(0, self._ring_segments)
                px = top_buf[idx, 0, 0]
                py = top_buf[idx, 0, 1]

                # Velocity points outward and upward
                angle = random.uniform(0.0, 2.0 * math.pi)
                spd = random.uniform(70.0, 160.0)
                vx = math.cos(angle) * spd
                vy = math.sin(angle) * spd - 40.0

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
