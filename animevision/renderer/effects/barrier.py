"""Defensive barrier visual effect."""

from __future__ import annotations

import math
import random

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect
from animevision.renderer.particles import ParticleSystem


class BarrierEffect(BaseEffect):
    """A glowing geometric shield that rotates and emits perimeter sparkles."""

    def __init__(
        self,
        x: float,
        y: float,
        particles: ParticleSystem,
        *,
        lifetime: float = 2.0,
        color: tuple[int, int, int] = (255, 100, 0),  # BGR Cyan-Blue (Barrier)
        size: float = 120.0,
        particle_cap: int = 25,
    ) -> None:
        """Initialize the barrier effect."""
        self.x = x
        self.y = y
        self._particles = particles
        self.lifetime = lifetime
        self.color = color
        self.size = size
        self.particle_cap = particle_cap

        self._time = 0.0
        self._done = False
        self._angle = 0.0

    def update(self, dt: float) -> None:
        """Advance time, rotate the shield, and emit perimeter sparkles."""
        self._time += dt
        if self._time >= self.lifetime:
            self._done = True
            return

        # Rotate shield
        self._angle += 1.5 * dt

        # Spawn boundary sparkles occasionally
        if random.random() < 0.25:
            # Pick a random point on the square perimeter
            r_angle = random.uniform(0, 2 * math.pi)
            px = self.x + math.cos(r_angle) * (self.size * 0.5)
            py = self.y + math.sin(r_angle) * (self.size * 0.5)

            # Velocity is slowly outwards
            vx = math.cos(r_angle) * 30.0
            vy = math.sin(r_angle) * 30.0
            self._particles.spawn(
                x=px,
                y=py,
                vx=vx,
                vy=vy,
                life=0.6,
                color=self.color,
                size=random.uniform(2.0, 4.0),
                fade=True,
            )

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw a rotating, glowing square shield with neon segments."""
        progress = self._time / self.lifetime
        if progress >= 1.0:
            return

        # Pulse scale
        pulse = 1.0 + 0.05 * math.sin(self._time * 12.0)
        sz = self.size * pulse

        cx, cy = int(self.x), int(self.y)
        h, w = overlay_rgba.shape[:2]
        if not (0 <= cx < w and 0 <= cy < h):
            return

        # Fade opacity
        alpha = int(220 * (1.0 - progress))

        # 1. Overlay Glow
        cv2.circle(overlay_rgba, (cx, cy), int(sz * 0.8), (*self.color, int(alpha * 0.15)), -1, cv2.LINE_AA)

        # 2. Draw rotating square vertices
        half_sz = sz * 0.5
        vertices = np.array([
            [-half_sz, -half_sz],
            [half_sz, -half_sz],
            [half_sz, half_sz],
            [-half_sz, half_sz]
        ], dtype=np.float32)

        # Rotate vertices
        cos_a = math.cos(self._angle)
        sin_a = math.sin(self._angle)
        rot_matrix = np.array([
            [cos_a, -sin_a],
            [sin_a, cos_a]
        ], dtype=np.float32)

        rotated = np.dot(vertices, rot_matrix.T)
        rotated[:, 0] += cx
        rotated[:, 1] += cy

        pts = rotated.astype(np.int32).reshape((-1, 1, 2))

        # Draw glow backings and sharp lines
        cv2.polylines(overlay_rgba, [pts], True, (*self.color, int(alpha * 0.5)), 6, cv2.LINE_AA)
        cv2.polylines(overlay_rgba, [pts], True, (255, 255, 255, alpha), 2, cv2.LINE_AA)

        # 3. Draw a inner circular energy node
        cv2.circle(overlay_rgba, (cx, cy), 15, (*self.color, int(alpha * 0.8)), -1, cv2.LINE_AA)
        cv2.circle(overlay_rgba, (cx, cy), 8, (255, 255, 255, alpha), -1, cv2.LINE_AA)

    def finished(self) -> bool:
        """Return True when the barrier is complete."""
        return self._done
