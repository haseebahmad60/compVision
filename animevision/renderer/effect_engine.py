"""Visual effects compositor."""

from __future__ import annotations

import numpy as np

__all__ = ["EffectEngine"]


class EffectEngine:
    """Manages the transparent effects overlay and composites it onto camera frames."""

    def __init__(self, size: tuple[int, int]) -> None:
        """Create the effect engine with the given resolution.

        Args:
            size: Screen size as (width, height).
        """
        self.width, self.height = size
        # Pre-allocate overlay in RGBA format (height, width, 4)
        self.overlay_rgba = np.zeros((self.height, self.width, 4), dtype=np.uint8)

    def clear_overlay(self) -> None:
        """Reset the overlay to fully transparent."""
        self.overlay_rgba.fill(0)

    def compose(self, frame_bgr: np.ndarray) -> np.ndarray:
        """Composite the transparent overlay onto a camera BGR frame.

        Using vectorized NumPy slicing for high performance.
        """
        # overlay_rgba is shape (H, W, 4)
        # frame_bgr is shape (H, W, 3)
        overlay_color = self.overlay_rgba[:, :, :3]
        alpha = self.overlay_rgba[:, :, 3:4] / 255.0

        # Standard linear interpolation: color * alpha + background * (1 - alpha)
        blended = (overlay_color * alpha + frame_bgr * (1.0 - alpha)).astype(np.uint8)
        return blended
