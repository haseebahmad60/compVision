"""Doctor Strange-style circular rotating portal effect."""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect
from animevision.utils.filters import OneEuroFilter

if TYPE_CHECKING:
    from animevision.core.config_manager import PortalConfig
    from animevision.renderer.particles import ParticleSystem

__all__ = ["PortalEffect", "RingEffect"]


class RingEffect:
    """Helper class to render rotating circular rings with dashed arcs."""

    def __init__(
        self,
        radius: float,
        color: tuple[int, int, int],
        speed: float = 1.0,
        thickness: int = 2,
        num_segments: int = 8,
        arc_angle: float = 30.0,
    ) -> None:
        """Create the rotating ring helper."""
        self.radius = radius
        self.color = color
        self.speed = speed
        self.thickness = thickness
        self.num_segments = num_segments
        self.arc_angle = arc_angle
        self.angle = 0.0

    def update(self, dt: float) -> None:
        """Advance the rotation angle."""
        self.angle += self.speed * dt

    def draw(self, overlay_rgba: np.ndarray, center: tuple[float, float], alpha: int = 255) -> None:
        """Draw the dashes of the rotating ring on the canvas."""
        cx, cy = int(center[0]), int(center[1])
        base_angle_deg = math.degrees(self.angle)
        for i in range(self.num_segments):
            start_angle = int(base_angle_deg + i * (360.0 / self.num_segments))
            end_angle = int(start_angle + self.arc_angle)
            cv2.ellipse(
                overlay_rgba,
                (cx, cy),
                (int(self.radius), int(self.radius)),
                0,
                start_angle,
                end_angle,
                (self.color[0], self.color[1], self.color[2], alpha),
                self.thickness,
                cv2.LINE_AA,
            )


class PortalEffect(BaseEffect):
    """Circular animated portal with rotating concentric rings, glow, and sparks."""

    def __init__(
        self,
        x: float,
        y: float,
        particles: ParticleSystem,
        config: PortalConfig,
        preset: str = "cinematic",
    ) -> None:
        """Initialize the portal effect."""
        self.x = x
        self.y = y
        self._particles = particles
        self._config = config
        self._preset = preset.lower()

        # Lifecycle state machine: "FADE_IN", "ACTIVE", "FADE_OUT"
        self._state = "FADE_IN"
        self._fade_progress = 0.0
        self._done = False
        self._time = 0.0

        # OneEuroFilters for smooth tracking of the palm center
        self._filter_x = OneEuroFilter(mincutoff=1.0, beta=config.smoothing_beta)
        self._filter_y = OneEuroFilter(mincutoff=1.0, beta=config.smoothing_beta)

        self.smoothed_x = self._filter_x.filter(x, 0.033)
        self.smoothed_y = self._filter_y.filter(y, 0.033)

        # Style options depending on the preset
        self._setup_preset_style()

    def _setup_preset_style(self) -> None:
        # Defaults match cinematic preset (gold/orange sparks)
        self.rings: list[RingEffect] = []
        radius = self._config.radius

        if self._preset == "minimal":
            # 1 simple white ring, thin lines
            self.rings.append(
                RingEffect(
                    radius=radius,
                    color=(240, 240, 240),
                    speed=0.6,
                    thickness=1,
                    num_segments=6,
                    arc_angle=40.0,
                )
            )
            self.particle_color = (255, 255, 255)
            self.spark_speed_mult = 0.5
        elif self._preset == "anime":
            # 2 fast opposite rings with magenta/cyan colors
            self.rings.append(
                RingEffect(
                    radius=radius,
                    color=(255, 100, 220),  # Pink/Magenta
                    speed=2.5,
                    thickness=2,
                    num_segments=8,
                    arc_angle=25.0,
                )
            )
            self.rings.append(
                RingEffect(
                    radius=radius * 0.85,
                    color=(240, 220, 80),  # Cyan
                    speed=-2.0,
                    thickness=2,
                    num_segments=6,
                    arc_angle=35.0,
                )
            )
            self.particle_color = (245, 160, 245)
            self.spark_speed_mult = 1.2
        else:  # cinematic (default)
            # 3 concentric gold/orange rotating rings
            self.rings.append(
                RingEffect(
                    radius=radius,
                    color=(40, 160, 255),  # Golden orange (BGR)
                    speed=1.5,
                    thickness=3,
                    num_segments=10,
                    arc_angle=20.0,
                )
            )
            self.rings.append(
                RingEffect(
                    radius=radius * 0.8,
                    color=(20, 120, 245),  # Brighter gold/orange
                    speed=-1.8,
                    thickness=2,
                    num_segments=8,
                    arc_angle=25.0,
                )
            )
            self.rings.append(
                RingEffect(
                    radius=radius * 0.6,
                    color=(80, 200, 255),  # Lighter yellow/orange
                    speed=2.2,
                    thickness=1,
                    num_segments=6,
                    arc_angle=30.0,
                )
            )
            self.particle_color = (35, 150, 250)
            self.spark_speed_mult = 1.0

    def update_position(self, x: float, y: float) -> None:
        """Update the raw target coordinate."""
        self.x = x
        self.y = y

    def stop(self) -> None:
        """Initiate fade-out cleanup."""
        if self._state != "FADE_OUT":
            self._state = "FADE_OUT"

    def update(self, dt: float) -> None:
        """Advance time, smooth coordinates, update rings, and emit sparks."""
        self._time += dt

        # Smooth position tracking
        self.smoothed_x = self._filter_x.filter(self.x, dt)
        self.smoothed_y = self._filter_y.filter(self.y, dt)

        # Update lifecycle fade states
        if self._state == "FADE_IN":
            self._fade_progress += dt * 4.0  # fade in fully in 0.25 seconds
            if self._fade_progress >= 1.0:
                self._fade_progress = 1.0
                self._state = "ACTIVE"
        elif self._state == "ACTIVE":
            # If the portal has a lifetime limit, auto-fade out
            if self._time >= self._config.lifetime:
                self.stop()
        elif self._state == "FADE_OUT":
            self._fade_progress -= dt * 3.0  # fade out in 0.33 seconds
            if self._fade_progress <= 0.0:
                self._fade_progress = 0.0
                self._done = True
                return

        # Update rotating rings
        for ring in self.rings:
            ring.update(dt)

        # Emit sparks from ring edge
        if self._state != "FADE_OUT" and self._config.particles_per_frame > 0:
            radius = self._config.radius
            for _ in range(self._config.particles_per_frame):
                angle = random.uniform(0, 2 * math.pi)
                # Compute starting point on circle edge
                spx = self.smoothed_x + radius * math.cos(angle)
                spy = self.smoothed_y + radius * math.sin(angle)

                # Velocity vectors pointing outwards with tangential spin component
                speed = random.uniform(30, 90) * self.spark_speed_mult
                tangent_speed = random.uniform(20, 60) * self.spark_speed_mult

                # Normal radial direction
                nx, ny = math.cos(angle), math.sin(angle)
                # Tangent direction (perpendicular)
                tx, ty = -ny, nx

                vx = nx * speed + tx * tangent_speed
                vy = ny * speed + ty * tangent_speed

                life = random.uniform(0.3, 0.7)
                size = random.uniform(1.5, 4.0)

                # Color variation
                b = max(10, min(255, self.particle_color[0] + random.randint(-20, 20)))
                g = max(10, min(255, self.particle_color[1] + random.randint(-20, 20)))
                r = max(10, min(255, self.particle_color[2] + random.randint(-20, 20)))

                self._particles.spawn(
                    x=spx,
                    y=spy,
                    vx=vx,
                    vy=vy,
                    life=life,
                    color=(b, g, r),
                    size=size,
                    fade=True,
                )

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render concentric rotating rings and overlay glow."""
        h, w = overlay_rgba.shape[:2]
        cx, cy = int(self.smoothed_x), int(self.smoothed_y)
        if not (0 <= cx < w and 0 <= cy < h):
            return

        alpha = int(255 * self._fade_progress)
        glow_max = int(self._config.glow_strength * self._fade_progress)

        # Render layered overlay glow
        if glow_max > 5 and self._preset != "minimal":
            num_layers = 4
            for i in range(num_layers, 0, -1):
                gl_rad = int(self._config.radius * (1.0 + i * 0.25))
                gl_alpha = int(glow_max * 0.15 * (1.0 - i / (num_layers + 1)))
                cv2.circle(
                    overlay_rgba,
                    (cx, cy),
                    gl_rad,
                    (
                        self.particle_color[0],
                        self.particle_color[1],
                        self.particle_color[2],
                        gl_alpha,
                    ),
                    -1,
                    cv2.LINE_AA,
                )

        # Draw concentric rings
        for ring in self.rings:
            ring.draw(overlay_rgba, (self.smoothed_x, self.smoothed_y), alpha)

    def finished(self) -> bool:
        """Return True when the fade-out is complete."""
        return self._done
