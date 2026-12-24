"""Spider-Man web projectile effect."""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import TYPE_CHECKING

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect

if TYPE_CHECKING:
    from animevision.renderer.particles import ParticleSystem

__all__ = ["WebProjectileEffect"]


class WebProjectileEffect(BaseEffect):
    """Fires a fast white projectile leaving a fading particle trail."""

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        particle_system: ParticleSystem,
        lifetime: float = 1.0,
        on_attach: Callable[[float, float], None] | None = None,
        frame_size: tuple[int, int] = (1280, 720),
        glow_radius: int = 14,
        trail_particles: int = 5,
    ) -> None:
        """Create the projectile effect."""
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self._particles = particle_system
        self.lifetime = lifetime
        self._on_attach = on_attach
        self.frame_size = frame_size
        self._glow_radius = glow_radius
        self._trail_particles = trail_particles
        self._done = False
        self._age = 0.0
        self._history: list[tuple[float, float]] = []

    def update(self, dt: float) -> None:
        """Advance the projectile position and spawn trail particles."""
        self.lifetime -= dt
        self._age += dt
        if self.lifetime <= 0:
            self._done = True
            return

        # Store current position in history for motion blur afterimages
        self._history.append((self.x, self.y))
        if len(self._history) > 9:
            self._history.pop(0)

        self.x += self.vx * dt
        self.y += self.vy * dt

        # Spawn trail particles drifting slightly opposite to movement
        for _ in range(self._trail_particles):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(15, 50)
            pvx = -self.vx * 0.15 + math.cos(angle) * speed
            pvy = -self.vy * 0.15 + math.sin(angle) * speed
            self._particles.spawn(
                x=self.x,
                y=self.y,
                vx=pvx,
                vy=pvy,
                life=random.uniform(0.25, 0.6),
                color=(245, 245, 245),
                size=random.uniform(3.0, 7.0),
                fade=True,
            )

        # Offscreen / screen edge attachment check
        width, height = self.frame_size
        hit = False
        cx, cy = self.x, self.y
        if self.x <= 0:
            cx = 0.0
            hit = True
        elif self.x >= width:
            cx = float(width)
            hit = True

        if self.y <= 0:
            cy = 0.0
            hit = True
        elif self.y >= height:
            cy = float(height)
            hit = True

        if hit:
            if self._on_attach:
                self._on_attach(cx, cy)
            self._done = True

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render the projectile head on the overlay canvas with motion blur afterimages."""
        h, w = overlay_rgba.shape[:2]

        # Draw a soft luminous runway below the sharper web filaments.
        history_len = len(self._history)
        points = [*self._history, (self.x, self.y)]
        for start, end in zip(points, points[1:], strict=False):
            sx, sy = int(start[0]), int(start[1])
            ex, ey = int(end[0]), int(end[1])
            if 0 <= sx < w and 0 <= sy < h or 0 <= ex < w and 0 <= ey < h:
                cv2.line(
                    overlay_rgba, (sx, sy), (ex, ey), (115, 205, 255, 72), 12, cv2.LINE_AA
                )

        speed = math.hypot(self.vx, self.vy)
        if speed > 1e-6 and len(points) > 1:
            normal_x, normal_y = -self.vy / speed, self.vx / speed
            for filament in range(3):
                filament_points: list[tuple[int, int]] = []
                phase = self._age * 34.0 + filament * math.tau / 3.0
                for index, (hx, hy) in enumerate(points):
                    progress = index / max(1, len(points) - 1)
                    offset = math.sin(progress * math.tau * 1.7 + phase) * (4.0 + filament)
                    filament_points.append(
                        (int(hx + normal_x * offset), int(hy + normal_y * offset))
                    )
                cv2.polylines(
                    overlay_rgba,
                    [np.asarray(filament_points, dtype=np.int32)],
                    False,
                    (235, 250, 255, 205 if filament == 0 else 150),
                    2 if filament == 0 else 1,
                    cv2.LINE_AA,
                )

            # Short cross-links make the moving streak read as webbing rather than a laser.
            for index in range(2, len(points), 3):
                hx, hy = points[index]
                span = 5.0 + 2.0 * math.sin(self._age * 28.0 + index)
                cv2.line(
                    overlay_rgba,
                    (int(hx - normal_x * span), int(hy - normal_y * span)),
                    (int(hx + normal_x * span), int(hy + normal_y * span)),
                    (255, 255, 255, 175),
                    1,
                    cv2.LINE_AA,
                )

        for idx, (hx, hy) in enumerate(self._history):
            frac = (idx + 1) / (history_len + 1)
            alpha = int(48 * frac)
            rad = int(self._glow_radius * 0.7 * frac)
            phx, phy = int(hx), int(hy)
            if 0 <= phx < w and 0 <= phy < h and rad > 0:
                cv2.circle(overlay_rgba, (phx, phy), rad, (255, 255, 255, alpha), -1, cv2.LINE_AA)

        # Draw main projectile head
        px, py = int(self.x), int(self.y)
        if 0 <= px < w and 0 <= py < h:
            # Large semi-transparent glow (BGRA)
            cv2.circle(
                overlay_rgba,
                (px, py),
                int(self._glow_radius * 1.45),
                (120, 210, 255, 65),
                -1,
                cv2.LINE_AA,
            )
            # Mid glow
            cv2.circle(
                overlay_rgba,
                (px, py),
                self._glow_radius,
                (230, 245, 255, 150),
                -1,
                cv2.LINE_AA,
            )
            # Inner solid white core
            cv2.circle(
                overlay_rgba,
                (px, py),
                int(self._glow_radius * 0.35),
                (255, 255, 255, 255),
                -1,
                cv2.LINE_AA,
            )

    def finished(self) -> bool:
        """Return True if projectile is dead."""
        return self._done
