"""Manager class for visual effects."""

from __future__ import annotations

import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect

__all__ = ["EffectManager"]


class EffectManager:
    """Manages active visual effects, driving updates and draws."""

    def __init__(self) -> None:
        """Create the effect manager."""
        self.effects: list[BaseEffect] = []

    def spawn(self, effect: BaseEffect) -> None:
        """Register and start a new visual effect.

        Args:
            effect: The effect instance to manage.
        """
        self.effects.append(effect)

    def update(self, dt: float) -> None:
        """Update all active effects, removing finished ones.

        Args:
            dt: Time elapsed since the last frame in seconds.
        """
        for effect in self.effects:
            effect.update(dt)
        self.effects = [e for e in self.effects if not e.finished()]

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render all active effects onto the transparent overlay.

        Args:
            overlay_rgba: Preallocated (height, width, 4) numpy array.
        """
        for effect in self.effects:
            effect.draw(overlay_rgba)
