"""Color grading render pass."""

from __future__ import annotations

import cv2
import numpy as np

from animevision.renderer.passes.base_pass import BaseRenderPass
from animevision.renderer.post_fx_controller import PostFxController


class GradingPass(BaseRenderPass):
    """Applies contrast, brightness, saturation, and color tinting presets.

    Uses preallocated buffers and OpenCV vectorized functions for efficiency.
    """

    def __init__(self, size: tuple[int, int], post_fx: PostFxController) -> None:
        """Create the grading pass.

        Args:
            size: Screen size as (width, height).
            post_fx: PostFxController reference.
        """
        super().__init__(size)
        self.post_fx = post_fx

        # Preallocated buffers for saturation adjustment
        self._gray_buffer = np.zeros((self.height, self.width), dtype=np.uint8)
        self._gray_3ch = np.zeros((self.height, self.width, 3), dtype=np.uint8)

        # Cool/Warm transform matrices (3x3 color transform matrices)
        # BGR layout:
        # Cool tint: boost Blue (index 0), reduce Red (index 2)
        self._cool_matrix = np.array(
            [[1.12, 0.0, 0.0],
             [0.0, 1.0, 0.0],
             [0.0, 0.0, 0.88]],
            dtype=np.float32,
        )
        # Warm tint: reduce Blue (index 0), boost Red (index 2)
        self._warm_matrix = np.array(
            [[0.88, 0.0, 0.0],
             [0.0, 1.0, 0.0],
             [0.0, 0.0, 1.12]],
            dtype=np.float32,
        )

    def process(self, frame_bgr: np.ndarray, overlay_rgba: np.ndarray, dt: float) -> np.ndarray:
        """Apply color adjustments and tints to the BGR frame."""
        del overlay_rgba, dt
        preset = self.post_fx.preset

        # Performance preset disables color grading to save CPU
        if preset == "performance":
            return frame_bgr

        grading = self.post_fx.grading_preset
        contrast = self.post_fx.contrast
        brightness = self.post_fx.brightness
        saturation = self.post_fx.saturation

        # 1. Apply Preset defaults
        if grading == "cinematic":
            contrast = 1.25
            brightness = -15.0
            saturation = 1.2
        elif grading == "cool":
            cv2.transform(frame_bgr, self._cool_matrix, dst=frame_bgr)
        elif grading == "warm":
            cv2.transform(frame_bgr, self._warm_matrix, dst=frame_bgr)

        # 2. Apply Contrast & Brightness
        if abs(contrast - 1.0) > 0.01 or abs(brightness) > 0.1:
            cv2.convertScaleAbs(
                frame_bgr,
                dst=frame_bgr,
                alpha=contrast,
                beta=brightness,
            )

        # 3. Apply Saturation
        if abs(saturation - 1.0) > 0.01:
            cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY, dst=self._gray_buffer)
            cv2.cvtColor(self._gray_buffer, cv2.COLOR_GRAY2BGR, dst=self._gray_3ch)
            cv2.addWeighted(
                frame_bgr,
                saturation,
                self._gray_3ch,
                1.0 - saturation,
                0,
                dst=frame_bgr,
            )

        return frame_bgr
