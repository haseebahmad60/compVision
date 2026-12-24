"""State and visual tests for the M7 Kamehameha power."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers.kamehameha.gestures import KamehamehaState
from animevision.powers.kamehameha.power import KamehamehaPower
from animevision.powers.power_context import PowerContext
from animevision.renderer.particles import ParticleSystem
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult


def _hand(label: str, palm_x: float, palm_y: float = 0.60) -> HandResult:
    landmarks = [Landmark(x=palm_x, y=palm_y, z=0.0) for _ in range(21)]
    landmarks[0] = Landmark(x=palm_x, y=palm_y + 0.18, z=0.0)
    landmarks[9] = Landmark(x=palm_x, y=palm_y, z=0.0)
    return HandResult(landmarks, label, (int(palm_x * 1280), 560), 0.99, True)


def _context() -> PowerContext:
    return PowerContext(
        config=ConfigManager("config/default.yaml", "config/powers.yaml"),
        particles=ParticleSystem(200),
        effects=MagicMock(),
        animation=MagicMock(),
        events=EventBus(),
        frame_size=(1280, 720),
    )


def test_kamehameha_full_state_machine_and_rendering() -> None:
    """Two close hands charge, spreading releases, and recovery returns to idle."""
    power = KamehamehaPower()
    power.setup(_context())
    close_hands = [_hand("Left", 0.46), _hand("Right", 0.54)]

    power.update(close_hands, None, 0.01)
    assert power.state is KamehamehaState.CHARGING
    power.update(close_hands, None, 1.35)
    assert power.status()["charge"] == 1.0

    power.update([_hand("Left", 0.25), _hand("Right", 0.75)], None, 0.01)
    assert power.state is KamehamehaState.FIRING
    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    power.draw(overlay)
    assert np.count_nonzero(overlay[:, :, 3]) > 1000

    power.update([], None, 0.79)
    assert power.state is KamehamehaState.RECOVER
    power.update([], None, 0.73)
    assert power.state is KamehamehaState.IDLE


def test_kamehameha_debug_fire_and_teardown() -> None:
    """Debug firing is deterministic and teardown removes active state."""
    power = KamehamehaPower()
    power.setup(_context())
    power.fire_debug((640.0, 500.0), (0.0, -1.0))

    assert power.state is KamehamehaState.FIRING
    assert power.get_screen_offset() != (0.0, 0.0)
    power.teardown()
    assert power.state is KamehamehaState.IDLE
    assert power.ctx is None
