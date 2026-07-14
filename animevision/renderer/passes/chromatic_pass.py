"""Chromatic separation/aberration render pass."""

from __future__ import annotations

import numpy as np

from animevision.renderer.passes.base_pass import BaseRenderPass
from animevision.renderer.post_fx_controller import PostFxController


class ChromaticPass(BaseRenderPass):
    """Splits and shifts the Red and Blue channels for a high-energy glitch/chromatic effect.

    Uses a preallocated destination buffer for allocation stability.
    """

    def __init__(self, size: tuple[int, int], post_fx: PostFxController) -> None:
        """Create the chromatic pass.

        Args:
            size: Screen size as (width, height).
            post_fx: PostFxController reference.
        """
        super().__init__(size)
        self.post_fx = post_fx
        self._dest_buffer = np.zeros((self.height, self.width, 3), dtype=np.uint8)

    def process(self, frame_bgr: np.ndarray, overlay_rgba: np.ndarray, dt: float) -> np.ndarray:
        """Shift the Red and Blue channels horizontally by the configured offset."""
        del overlay_rgba, dt
        preset = self.post_fx.preset

        # Performance preset disables chromatic separation to save CPU
        if preset == "performance":
            return frame_bgr

        # Base offset is controlled by powers, but also scales with camera shake
        base_offset = self.post_fx.chromatic_offset
        shake_amt = self.post_fx.shake_amplitude

        # Tie to shake for a natural high-impact look
        offset = int(base_offset + min(8, int(shake_amt * 0.4)))

        if offset <= 0:
            return frame_bgr

        # Perform channel shifting using preallocated buffer
        np.copyto(self._dest_buffer, frame_bgr)

        # Red channel (BGR index 2) shifted right
        self._dest_buffer[:, offset:, 2] = frame_bgr[:, :-offset, 2]
        # Blue channel (BGR index 0) shifted left
        self._dest_buffer[:, :-offset, 0] = frame_bgr[:, offset:, 0]

        return self._dest_buffer
