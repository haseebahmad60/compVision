"""Continuous particle emitter debug burst effect."""

from __future__ import annotations

import math
import random

import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect
from animevision.renderer.particles import ParticleSystem

__all__ = ["DebugBurstEffect"]


class DebugBurstEffect(BaseEffect):
    """Spawns particles continuously at a target position until stopped."""

    def __init__(self, system: ParticleSystem, x: float = 0.0, y: float = 0.0) -> None:
        """Create the burst effect.

        Args:
            system: Shared ParticleSystem pool.
            x: Starting X coordinate.
            y: Starting Y coordinate.
        """
        self._system = system
        self.x = x
        self.y = y
        self._active = True
        self._spawn_timer = 0.0
        self._spawn_rate = 0.02  # seconds between particle spawns

    def update_position(self, x: float, y: float) -> None:
        """Move the emitter anchor to follow the hand.

        Args:
            x: Target X coordinate.
            y: Target Y coordinate.
        """
        self.x = x
        self.y = y

    def stop(self) -> None:
        """Stop spawning new particles and fade out."""
        self._active = False

    def update(self, dt: float) -> None:
        """Advance emitter time and spawn new particles if active."""
        if not self._active:
            return

        self._spawn_timer += dt
        while self._spawn_timer >= self._spawn_rate:
            self._spawn_timer -= self._spawn_rate
            angle = random.uniform(0.0, 2.0 * math.pi)
            speed = random.uniform(50.0, 200.0)
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed
            life = random.uniform(0.4, 0.9)
            size = random.uniform(2.0, 6.0)
            color = (random.randint(50, 255), random.randint(50, 255), random.randint(50, 255))
            self._system.spawn(self.x, self.y, vx, vy, life, color, size, fade=True)

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Drawing is delegated to the shared ParticleSystem."""
        pass

    def finished(self) -> bool:
        """Finished once stopped.

        The existing particles will continue updating/fading in the shared system.
        """
        return not self._active
