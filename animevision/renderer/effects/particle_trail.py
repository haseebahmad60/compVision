"""Cinematic fingertip particle trail effect."""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect

if TYPE_CHECKING:
    from animevision.renderer.particles import ParticleSystem

__all__ = ["ParticleTrailEffect"]


class ParticleTrailEffect(BaseEffect):
    """Traces fingertip coordinates, drawing a smooth fading trail and wake particles."""

    def __init__(
        self,
        particles: ParticleSystem,
        preset: str = "cinematic",
        thickness: int = 4,
        lifetime: float = 0.4,
    ) -> None:
        """Initialize the trail effect."""
        self._particles = particles
        self._preset = preset.lower()
        self.thickness = thickness
        self.lifetime = lifetime

        # List of points, each stores (x, y, age)
        self.points: list[tuple[float, float, float]] = []
        self._active = True

        # Style setups based on presets
        self._setup_preset_style()

    def _setup_preset_style(self) -> None:
        if self._preset == "minimal":
            self.color = (230, 230, 230)  # Light gray/white
            self.glow_radius = 0
            self.particle_spawn_chance = 0.0
            self.particle_color = (255, 255, 255)
        elif self._preset == "anime":
            self.color = (255, 120, 80)  # Vibrant blue/cyan (BGR)
            self.glow_radius = 8
            self.particle_spawn_chance = 0.6
            self.particle_color = (255, 150, 100)
        else:  # cinematic (default)
            self.color = (255, 230, 170)
            self.glow_radius = 8
            self.particle_spawn_chance = 0.35
            self.particle_color = (255, 210, 120)

    def add_point(self, x: float, y: float) -> None:
        """Append a new coordinate point at age 0.0."""
        if not self._active:
            return
        # Avoid duplicate points to prevent division by zero in geometry calculations
        if self.points and math.hypot(x - self.points[-1][0], y - self.points[-1][1]) < 1.0:
            return
        self.points.append((x, y, 0.0))

    def stop(self) -> None:
        """Stop adding new points and let the existing ones fade out naturally."""
        self._active = False

    def update(self, dt: float) -> None:
        """Age trail points, clean expired ones, and spawn wake particles."""
        # Age existing points
        updated_points = []
        for x, y, age in self.points:
            new_age = age + dt
            if new_age < self.lifetime:
                updated_points.append((x, y, new_age))
        self.points = updated_points

        # Spawn wake particles at the trail tip
        if self._active and self.points and random.random() < self.particle_spawn_chance:
            tx, ty, _ = self.points[-1]
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(20, 70)
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed

            self._particles.spawn(
                x=tx,
                y=ty,
                vx=vx,
                vy=vy,
                life=random.uniform(0.2, 0.5),
                color=self.particle_color,
                size=random.uniform(1.5, 3.5),
                fade=True,
            )

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw smooth connected fading segments and overlay tip glow."""
        h, w = overlay_rgba.shape[:2]
        if not self.points:
            return

        # 1. Draw glowing background trail
        if self.glow_radius > 0:
            for j in range(len(self.points) - 1):
                p1 = self.points[j]
                p2 = self.points[j + 1]
                age_mid = (p1[2] + p2[2]) / 2.0
                ratio = 1.0 - (age_mid / self.lifetime)
                if ratio <= 0.0:
                    continue
                alpha = int(90 * ratio)
                thick = int(self.glow_radius * ratio)
                if thick < 1:
                    thick = 1
                cv2.line(
                    overlay_rgba,
                    (int(p1[0]), int(p1[1])),
                    (int(p2[0]), int(p2[1])),
                    (self.particle_color[0], self.particle_color[1], self.particle_color[2], alpha),
                    thick,
                    cv2.LINE_AA,
                )

        # 2. Draw core solid trail
        for j in range(len(self.points) - 1):
            p1 = self.points[j]
            p2 = self.points[j + 1]
            age_mid = (p1[2] + p2[2]) / 2.0
            ratio = 1.0 - (age_mid / self.lifetime)
            if ratio <= 0.0:
                continue
            alpha = int(255 * ratio)
            thick = int(self.thickness * ratio)
            if thick < 1:
                thick = 1
            cv2.line(
                overlay_rgba,
                (int(p1[0]), int(p1[1])),
                (int(p2[0]), int(p2[1])),
                (self.color[0], self.color[1], self.color[2], alpha),
                thick,
                cv2.LINE_AA,
            )

        # 3. Draw tip indicator at the newest point
        tx, ty, _ = self.points[-1]
        ptx, pty = int(tx), int(ty)
        if 0 <= ptx < w and 0 <= pty < h:
            # Draw bright core
            cv2.circle(overlay_rgba, (ptx, pty), 4, (255, 255, 255, 255), -1, cv2.LINE_AA)

    def finished(self) -> bool:
        """Finished when stopped and all points have decayed."""
        return not self._active and not self.points
