"""Flame cast visual effect."""

from __future__ import annotations

import math
import random

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect
from animevision.renderer.particles import ParticleSystem


class FlameEffect(BaseEffect):
    """A rising pillar of fire that emits glowing floating embers."""

    def __init__(
        self,
        x: float,
        y: float,
        particles: ParticleSystem,
        *,
        lifetime: float = 1.5,
        color: tuple[int, int, int] = (0, 69, 255),  # BGR Red-Orange (Flame)
        height: float = 140.0,
        particle_cap: int = 30,
    ) -> None:
        """Initialize the flame effect."""
        self.x = x
        self.y = y
        self._particles = particles
        self.lifetime = lifetime
        self.color = color
        self.height = height
        self.particle_cap = particle_cap

        self._time = 0.0
        self._done = False
        self._particle_budget = 0.0

    def update(self, dt: float) -> None:
        """Advance the timer and emit rising embers."""
        self._time += dt
        if self._time >= self.lifetime:
            self._done = True
            return

        # Emit particles at a steady rate up to the cap
        rate = 40.0  # embers per second
        self._particle_budget += dt * rate
        count = min(int(self._particle_budget), 5)
        self._particle_budget -= count

        # Color palette for flames (orange/red/yellow)
        colors = [
            self.color,  # Orange
            (0, 0, 255),  # Red
            (0, 180, 255),  # Yellow
        ]

        for _ in range(count):
            color = random.choice(colors)
            angle = random.uniform(-0.15, 0.15) - math.pi * 0.5
            speed = random.uniform(80.0, 160.0)
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed
            life = random.uniform(0.5, 0.9)
            size = random.uniform(3.0, 7.0)

            self._particles.spawn(
                x=self.x + random.uniform(-15.0, 15.0),
                y=self.y,
                vx=vx,
                vy=vy,
                life=life,
                color=color,
                size=size,
                fade=True,
            )

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw a layered, flickering flame core and pillar."""
        progress = self._time / self.lifetime
        if progress >= 1.0:
            return

        cx, cy = int(self.x), int(self.y)
        h, w = overlay_rgba.shape[:2]
        if not (0 <= cx < w and 0 <= cy < h):
            return

        # Fade factor
        alpha = int(210 * (1.0 - progress))

        # Render flickering overlapping flame tongues
        flicker = math.sin(self._time * 25.0) * 10.0
        active_height = int(self.height * (0.3 + 0.7 * math.sin(progress * math.pi)))

        # Outer flame shape (polygon or concentric ellipses)
        for i in range(3):
            scale = 1.0 - (i * 0.25)
            w_ell = int(25 * scale)
            h_ell = int(active_height * scale)
            y_offset = int((active_height - h_ell) * 0.5 + flicker * (i + 1) * 0.1)

            cv2.ellipse(
                overlay_rgba,
                (cx, cy - y_offset),
                (w_ell, h_ell),
                0,
                0,
                360,
                (*self.color, int(alpha * 0.35 / (i + 1))),
                -1,
                cv2.LINE_AA,
            )

        # Draw a bright inner core
        cv2.ellipse(
            overlay_rgba,
            (cx, cy),
            (8, int(active_height * 0.5)),
            0,
            0,
            360,
            (200, 240, 255, alpha),
            -1,
            cv2.LINE_AA,
        )

    def finished(self) -> bool:
        """Return True when the flame is complete."""
        return self._done
