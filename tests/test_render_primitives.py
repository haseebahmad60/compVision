"""Tests for reusable glow and beam rendering primitives."""

from __future__ import annotations

import numpy as np

from animevision.renderer.effects.beams import draw_energy_beam
from animevision.renderer.effects.glows import radial_glow


def test_glow_and_beam_write_transparent_overlay() -> None:
    """Layered primitives produce visible color and alpha without resizing the canvas."""
    overlay = np.zeros((120, 200, 4), dtype=np.uint8)
    radial_glow(overlay, (40, 60), 30, (255, 120, 20), 1.0)
    draw_energy_beam(overlay, (60, 60), (180, 60), 8, (255, 120, 20))

    assert overlay.shape == (120, 200, 4)
    assert np.count_nonzero(overlay[:, :, 3]) > 100
    assert overlay[60, 40, 3] == 255
    assert overlay[60, 120, 3] > 0
