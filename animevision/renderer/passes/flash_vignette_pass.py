"""Screen flash and vignette render pass."""

from __future__ import annotations

import math

import cv2
import numpy as np

from animevision.renderer.passes.base_pass import BaseRenderPass
from animevision.renderer.post_fx_controller import PostFxController


class FlashVignettePass(BaseRenderPass):
    """Applies a screen-wide color flash overlay and a dark radial vignette.

    Uses preallocated distance matrices and channel-merge buffers for performance.
    """

    def __init__(self, size: tuple[int, int], post_fx: PostFxController) -> None:
        """Create the flash and vignette pass.

        Args:
            size: Screen size as (width, height).
            post_fx: PostFxController reference.
        """
        super().__init__(size)
        self.post_fx = post_fx

        # Preallocate vignette distance ratio matrix
        cx, cy = self.width / 2.0, self.height / 2.0
        grid_x, grid_y = np.meshgrid(np.arange(self.width), np.arange(self.height))
        dx = grid_x - cx
        dy = grid_y - cy
        dist = np.hypot(dx, dy)
        max_dist = math.hypot(cx, cy)

        # Preallocated float32 ratio (0.0 at center, 1.0 at corners)
        self._dist_ratio = (dist / max_dist).astype(np.float32)

        # Preallocated buffers for mask building
        self._mask_float = np.zeros((self.height, self.width), dtype=np.float32)
        self._mask_uint8 = np.zeros((self.height, self.width), dtype=np.uint8)
        self._vignette_mask_3ch = np.zeros((self.height, self.width, 3), dtype=np.uint8)

        # Preallocated flash buffer
        self._flash_overlay = np.zeros((self.height, self.width, 3), dtype=np.uint8)

    def process(self, frame_bgr: np.ndarray, overlay_rgba: np.ndarray, dt: float) -> np.ndarray:
        """Apply the active flash and vignette to the BGR frame."""
        del overlay_rgba, dt

        # 1. Apply Vignette if active
        intensity = self.post_fx.vignette_intensity
        if intensity > 0.01:
            # mask_float = 255.0 - (255.0 * intensity) * dist_ratio
            np.multiply(self._dist_ratio, 255.0 * intensity, dst=self._mask_float)
            np.subtract(255.0, self._mask_float, dst=self._mask_float)

            # Cast and merge channels
            np.clip(self._mask_float, 0, 255, out=self._mask_float)
            self._mask_float.astype(np.uint8, copy=False, cast=True)
            np.copyto(self._mask_uint8, self._mask_float)

            cv2.merge((self._mask_uint8, self._mask_uint8, self._mask_uint8), dst=self._vignette_mask_3ch)
            cv2.multiply(frame_bgr, self._vignette_mask_3ch, dst=frame_bgr, scale=1.0 / 255.0)

        # 2. Apply Screen Flash if active
        flash_a = self.post_fx.flash_alpha
        if flash_a > 0.01:
            color = self.post_fx.flash_color
            self._flash_overlay[:, :] = color
            cv2.addWeighted(
                frame_bgr,
                1.0 - flash_a,
                self._flash_overlay,
                flash_a,
                0,
                dst=frame_bgr,
            )

        return frame_bgr
