"""Energy explosion visual effect."""

from __future__ import annotations

import math
import random

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect
from animevision.renderer.particles import ParticleSystem


class ExplosionEffect(BaseEffect):
    """An expanding energy burst effect with shockwave rings and radial sparks."""

    def __init__(
        self,
        x: float,
        y: float,
        particles: ParticleSystem,
        *,
        lifetime: float = 0.8,
        color: tuple[int, int, int] = (0, 165, 255),  # BGR Orange
        max_radius: float = 180.0,
        particle_cap: int = 40,
    ) -> None:
        """Initialize the explosion effect."""
        self.x = x
        self.y = y
        self._particles = particles
        self.lifetime = lifetime
        self.color = color
        self.max_radius = max_radius
        self.particle_cap = particle_cap

        self._time = 0.0
        self._done = False
        self._triggered = False

    def update(self, dt: float) -> None:
        """Advance the explosion timeline and emit radial sparks once."""
        self._time += dt
        if self._time >= self.lifetime:
            self._done = True
            return

        if not self._triggered:
            self._triggered = True
            # Spawn radial explosion sparks up to the cap
            count = min(self.particle_cap, 50)
            for i in range(count):
                angle = (i * 2.0 * math.pi / count) + random.uniform(-0.1, 0.1)
                speed = random.uniform(150.0, 350.0)
                vx = math.cos(angle) * speed
                vy = math.sin(angle) * speed
                life = random.uniform(0.4, 0.7)
                size = random.uniform(2.5, 6.0)

                # Add some color variation around the base color
                b = max(0, min(255, self.color[0] + random.randint(-15, 15)))
                g = max(0, min(255, self.color[1] + random.randint(-15, 15)))
                r = max(0, min(255, self.color[2] + random.randint(-15, 15)))

                self._particles.spawn(
                    x=self.x,
                    y=self.y,
                    vx=vx,
                    vy=vy,
                    life=life,
                    color=(b, g, r),
                    size=size,
                    fade=True,
                )

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw an expanding shockwave ring and central core flash."""
        progress = self._time / self.lifetime
        if progress >= 1.0:
            return

        cx, cy = int(self.x), int(self.y)
        h, w = overlay_rgba.shape[:2]
        if not (0 <= cx < w and 0 <= cy < h):
            return

        # 1. Shockwave rings
        radius = int(self.max_radius * (0.1 + 0.9 * progress))
        alpha = int(255 * (1.0 - progress))

        # Outer thick glow
        cv2.circle(overlay_rgba, (cx, cy), radius, (*self.color, int(alpha * 0.4)), 6, cv2.LINE_AA)
        # Inner sharp ring
        cv2.circle(overlay_rgba, (cx, cy), radius, (255, 255, 255, alpha), 2, cv2.LINE_AA)

        # 2. Central core flash
        core_radius = max(5, int(40 * (1.0 - progress)))
        cv2.circle(overlay_rgba, (cx, cy), core_radius, (255, 255, 255, alpha), -1, cv2.LINE_AA)

    def finished(self) -> bool:
        """Return True when the explosion is complete."""
        return self._done
