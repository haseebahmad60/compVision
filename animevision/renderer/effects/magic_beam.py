"""Magic beam visual effect for the Infinity rune."""

from __future__ import annotations

import math
import random

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect
from animevision.renderer.particles import ParticleSystem


class MagicBeamEffect(BaseEffect):
    """A sustained, textured laser beam with secondary energy rings and high-speed sparks."""

    def __init__(
        self,
        x: float,
        y: float,
        particles: ParticleSystem,
        *,
        lifetime: float = 1.2,
        color: tuple[int, int, int] = (255, 0, 180),  # BGR Magenta/Purple (Magic)
        beam_length: float = 1200.0,
        direction: tuple[float, float] = (1.0, 0.0),
        particle_cap: int = 40,
    ) -> None:
        """Initialize the magic beam effect."""
        self.x = x
        self.y = y
        self._particles = particles
        self.lifetime = lifetime
        self.color = color
        self.beam_length = beam_length

        # Normalize direction
        length = math.hypot(*direction)
        if length > 1e-6:
            self.direction = (direction[0] / length, direction[1] / length)
        else:
            self.direction = (1.0, 0.0)

        self.particle_cap = particle_cap
        self._time = 0.0
        self._done = False
        self._particle_budget = 0.0

    def update(self, dt: float) -> None:
        """Advance time and spawn streaming sparks along the beam path."""
        self._time += dt
        if self._time >= self.lifetime:
            self._done = True
            return

        # Emit sparks along the beam direction
        self._particle_budget += dt * 35.0
        count = min(int(self._particle_budget), 5)
        self._particle_budget -= count

        for _ in range(count):
            # Pick a random point along the beam length
            dist = random.uniform(0.0, self.beam_length * 0.8)
            px = self.x + self.direction[0] * dist
            py = self.y + self.direction[1] * dist

            # Particle velocity follows the beam with a slight radial spread
            angle = math.atan2(self.direction[1], self.direction[0]) + random.uniform(-0.1, 0.1)
            speed = random.uniform(200.0, 450.0)
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed

            self._particles.spawn(
                x=px,
                y=py,
                vx=vx,
                vy=vy,
                life=random.uniform(0.2, 0.4),
                color=self.color,
                size=random.uniform(1.5, 3.5),
                fade=True,
            )

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw the main beam line, thick neon backing, and rotating energy rings."""
        progress = self._time / self.lifetime
        if progress >= 1.0:
            return

        # Compute beam endpoints
        p1 = (int(self.x), int(self.y))
        p2 = (
            int(self.x + self.direction[0] * self.beam_length),
            int(self.y + self.direction[1] * self.beam_length)
        )

        alpha = int(240 * (1.0 - progress))
        thickness = max(2, int(15 * math.sin(progress * math.pi)))

        # 1. Broad outer glow backing
        cv2.line(overlay_rgba, p1, p2, (*self.color, int(alpha * 0.3)), thickness * 3, cv2.LINE_AA)

        # 2. Main color body
        cv2.line(overlay_rgba, p1, p2, (*self.color, int(alpha * 0.8)), thickness, cv2.LINE_AA)

        # 3. White hot core
        cv2.line(overlay_rgba, p1, p2, (255, 255, 255, alpha), max(1, thickness // 3), cv2.LINE_AA)

        # 4. Draw expanding/rotating rings along the beam path
        num_rings = 4
        for i in range(num_rings):
            dist_along = (i + 1) * 160.0 + self._time * 200.0
            if dist_along > self.beam_length:
                continue

            rx = self.x + self.direction[0] * dist_along
            ry = self.y + self.direction[1] * dist_along

            # Draw small perpendicular ring slice (ellipse)
            angle_deg = int(math.degrees(math.atan2(self.direction[1], self.direction[0])))
            cv2.ellipse(
                overlay_rgba,
                (int(rx), int(ry)),
                (12, int(thickness * 2.5)),
                angle_deg,
                0,
                360,
                (*self.color, int(alpha * 0.6)),
                2,
                cv2.LINE_AA,
            )

    def finished(self) -> bool:
        """Return True when the beam is complete."""
        return self._done
