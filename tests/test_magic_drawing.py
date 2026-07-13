"""Persistence and interaction tests for the M8 Magic Drawing power."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus, GestureStartedEvent
from animevision.gesture.gesture_types import GestureType
from animevision.powers.magic_drawing.power import MagicDrawingPower
from animevision.powers.power_context import PowerContext
from animevision.renderer.particles import ParticleSystem
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult


def _hand(x: float, y: float) -> HandResult:
    landmarks = [Landmark(x=x, y=y, z=0.0) for _ in range(21)]
    landmarks[8] = Landmark(x=x, y=y, z=0.0)
    return HandResult(landmarks, "Right", (int(x * 320), int(y * 180)), 0.99, True)


def _context() -> PowerContext:
    return PowerContext(
        config=ConfigManager("config/default.yaml", "config/powers.yaml"),
        particles=ParticleSystem(100),
        effects=MagicMock(),
        animation=MagicMock(),
        events=EventBus(),
        frame_size=(320, 180),
    )


def test_magic_drawing_persists_and_clears_with_fade() -> None:
    """Pointing paints on one allocated canvas and clear removes the stroke."""
    ctx = _context()
    power = MagicDrawingPower()
    power.setup(ctx)
    canvas = power.canvas
    assert canvas is not None

    ctx.events.publish(GestureStartedEvent("Right", GestureType.POINT))
    power.update([_hand(0.30, 0.40)], None, 1 / 30)
    power.update([_hand(0.65, 0.62)], None, 1 / 30)

    assert power.canvas is canvas
    assert np.count_nonzero(canvas[:, :, 3]) > 0
    overlay = np.zeros_like(canvas)
    power.draw(overlay)
    assert np.count_nonzero(overlay[:, :, 3]) > 0

    ctx.events.publish(GestureStartedEvent("Right", GestureType.CLOSED_FIST))
    # Update with dt smaller than clear_duration (0.34) to trigger fade rendering
    power.update([], None, 0.1)
    overlay_fade = np.zeros_like(canvas)
    power.draw(overlay_fade)
    assert np.count_nonzero(overlay_fade[:, :, 3]) > 0

    power.update([], None, 0.25)  # 0.1 + 0.25 = 0.35 >= 0.34
    assert not np.any(canvas)


def test_magic_drawing_teardown_releases_private_surfaces() -> None:
    """Switching away unsubscribes and releases full-resolution buffers."""
    ctx = _context()
    power = MagicDrawingPower()
    power.setup(ctx)
    power.teardown()

    assert power.canvas is None
    assert power.ctx is None
