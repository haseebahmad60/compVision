"""Tests for the EffectManager visual effects runner."""

from __future__ import annotations

import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect
from animevision.renderer.effects.effect_manager import EffectManager


class DummyEffect(BaseEffect):
    """Simple test effect that counts updates and finished after 2 frames."""

    def __init__(self) -> None:
        self.update_count = 0
        self.draw_count = 0

    def update(self, dt: float) -> None:
        self.update_count += 1

    def draw(self, overlay_rgba: np.ndarray) -> None:
        self.draw_count += 1
        overlay_rgba[0, 0] = [255, 255, 255, 255]

    def finished(self) -> bool:
        return self.update_count >= 2


def test_effect_manager_lifecycle() -> None:
    """Verifies that EffectManager updates, draws, and cleans up finished effects."""
    manager = EffectManager()
    effect = DummyEffect()

    manager.spawn(effect)
    assert len(manager.effects) == 1

    # Create canvas
    canvas = np.zeros((4, 4, 4), dtype=np.uint8)

    # First update
    manager.update(0.1)
    assert len(manager.effects) == 1
    assert effect.update_count == 1

    manager.draw(canvas)
    assert effect.draw_count == 1
    assert np.all(canvas[0, 0] == [255, 255, 255, 255])

    # Second update -> effect should mark finished and be removed
    manager.update(0.1)
    assert len(manager.effects) == 0
    assert effect.update_count == 2
