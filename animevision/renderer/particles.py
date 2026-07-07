"""CPU-based particle pool system."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

__all__ = ["Particle", "ParticleSystem"]


@dataclass
class Particle:
    """A single particle in the preallocated pool."""

    active: bool = False
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    life: float = 0.0
    max_life: float = 0.0
    color: tuple[int, int, int] = (255, 255, 255)  # BGR
    size: float = 5.0
    fade: bool = True


class ParticleSystem:
    """Pre-allocated pool of particles to prevent runtime allocation overhead."""

    def __init__(self, max_particles: int = 500) -> None:
        """Create the particle pool."""
        self.max_particles = max_particles
        self.pool = [Particle() for _ in range(max_particles)]

    def spawn(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        life: float,
        color: tuple[int, int, int],
        size: float,
        fade: bool = True,
    ) -> None:
        """Find the first inactive particle slot and initialize it."""
        for p in self.pool:
            if not p.active:
                p.active = True
                p.x = x
                p.y = y
                p.vx = vx
                p.vy = vy
                p.life = life
                p.max_life = life
                p.color = color
                p.size = size
                p.fade = fade
                return

    def update(self, dt: float) -> None:
        """Update active particles and age them."""
        for p in self.pool:
            if p.active:
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.life -= dt
                if p.life <= 0.0:
                    p.active = False

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw active particles onto the transparent RGBA overlay canvas."""
        for p in self.pool:
            if p.active:
                # Calculate alpha based on remaining life ratio
                ratio = p.life / p.max_life if p.max_life > 0.0 else 0.0
                alpha = int(255 * ratio) if p.fade else 255
                # Color is BGR in Particle, we write BGRA to overlay_rgba
                color_bgra = (int(p.color[0]), int(p.color[1]), int(p.color[2]), alpha)
                cv2.circle(
                    overlay_rgba,
                    (int(p.x), int(p.y)),
                    int(max(1, int(p.size))),
                    color_bgra,
                    -1,
                    cv2.LINE_AA,
                )
