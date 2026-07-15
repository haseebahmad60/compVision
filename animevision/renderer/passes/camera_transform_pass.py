"""Camera transform render pass for shake and zoom."""

from __future__ import annotations

import cv2
import numpy as np

from animevision.renderer.passes.base_pass import BaseRenderPass
from animevision.renderer.post_fx_controller import PostFxController


class CameraTransformPass(BaseRenderPass):
    """Applies camera shake translation and zoom scale using a single cv2.warpAffine pass.

    Uses a preallocated destination buffer for allocation stability.
    """

    def __init__(self, size: tuple[int, int], post_fx: PostFxController) -> None:
        """Create the transform pass.

        Args:
            size: Screen size as (width, height).
            post_fx: PostFxController reference.
        """
        super().__init__(size)
        self.post_fx = post_fx
        self._dest_buffer = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        self._matrix = np.zeros((2, 3), dtype=np.float32)
        self._cx = self.width / 2.0
        self._cy = self.height / 2.0

    def process(self, frame_bgr: np.ndarray, overlay_rgba: np.ndarray, dt: float) -> np.ndarray:
        """Apply combined zoom and shake translation to the BGR frame.

        Returns:
            The warped BGR frame from the preallocated buffer.
        """
        del overlay_rgba, dt
        if self.post_fx.preset == "performance":
            return frame_bgr
        zoom = self.post_fx.zoom_factor
        dx, dy = self.post_fx.get_shake_offset()
        dx += self.post_fx.swing_offset[0]
        dy += self.post_fx.swing_offset[1]

        # If there is no active shake or zoom, return the frame in-place
        if abs(zoom - 1.0) < 1e-4 and abs(dx) < 0.1 and abs(dy) < 0.1:
            return frame_bgr

        # Combined Scale-Translate Affine Matrix
        # M_zoom = [ [s, 0, cx*(1-s)], [0, s, cy*(1-s)] ]
        # M_total = [ [s, 0, cx*(1-s) + dx], [0, s, cy*(1-s) + dy] ]
        tx = self._cx * (1.0 - zoom) + dx
        ty = self._cy * (1.0 - zoom) + dy
        self._matrix[0] = (zoom, 0.0, tx)
        self._matrix[1] = (0.0, zoom, ty)

        cv2.warpAffine(
            frame_bgr,
            self._matrix,
            (self.width, self.height),
            dst=self._dest_buffer,
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0),
        )
        return self._dest_buffer
