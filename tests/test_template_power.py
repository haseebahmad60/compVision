"""Contract test for the copyable M5 power template."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers._template.power import TemplatePower
from animevision.powers.power_context import PowerContext
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult


def test_template_power_draws_at_index_fingertip() -> None:
    """The reference plugin runs end-to-end without engine-specific hooks."""
    context = PowerContext(
        config=ConfigManager("config/default.yaml", "config/powers.yaml"),
        particles=MagicMock(),
        effects=MagicMock(),
        animation=MagicMock(),
        events=EventBus(),
        frame_size=(200, 100),
    )
    landmarks = [Landmark(0.5, 0.5, 0.0) for _ in range(21)]
    landmarks[8] = Landmark(0.75, 0.40, 0.0)
    hand = HandResult(landmarks, "Right", (100, 50), 1.0, True)
    power = TemplatePower()
    power.setup(context)
    power.update([hand], None, 1 / 30)
    overlay = np.zeros((100, 200, 4), dtype=np.uint8)
    power.draw(overlay)

    assert overlay[40, 150, 3] == 255
