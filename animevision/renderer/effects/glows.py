"""Allocation-light glow drawing primitives for RGBA overlays."""

from __future__ import annotations

import cv2
import numpy as np

__all__ = ["radial_glow"]


def radial_glow(
    overlay_rgba: np.ndarray,
    center: tuple[int, int],
    radius: int,
    color: tuple[int, int, int],
    intensity: float = 1.0,
    rings: int = 6,
) -> None:
    """Draw a soft radial glow using a bounded set of filled circles."""
    safe_radius = max(1, radius)
    safe_rings = max(2, rings)
    strength = max(0.0, min(1.0, intensity))
    for index in range(safe_rings, 0, -1):
        fraction = index / safe_rings
        alpha = int(255 * strength * (1.0 - fraction) ** 2)
        cv2.circle(
            overlay_rgba,
            center,
            max(1, int(safe_radius * fraction)),
            (*color, alpha),
            -1,
            cv2.LINE_AA,
        )
    cv2.circle(overlay_rgba, center, max(1, safe_radius // 8), (*color, 255), -1, cv2.LINE_AA)
