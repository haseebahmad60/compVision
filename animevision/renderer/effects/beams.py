"""Layered energy-beam drawing primitives for RGBA overlays."""

from __future__ import annotations

import cv2
import numpy as np

__all__ = ["draw_energy_beam"]


def draw_energy_beam(
    overlay_rgba: np.ndarray,
    start: tuple[int, int],
    end: tuple[int, int],
    width: int,
    color: tuple[int, int, int],
    core_intensity: float = 1.0,
) -> None:
    """Draw a luminous beam as bounded glow, body, and white-hot core layers."""
    beam_width = max(2, width)
    intensity = max(0.0, min(1.0, core_intensity))
    layers = (
        (beam_width * 3, (*color, int(45 * intensity))),
        (beam_width * 2, (*color, int(90 * intensity))),
        (beam_width, (*color, int(220 * intensity))),
        (max(1, beam_width // 3), (255, 255, 255, int(255 * intensity))),
    )
    for thickness, layer_color in layers:
        cv2.line(overlay_rgba, start, end, layer_color, thickness, cv2.LINE_AA)
