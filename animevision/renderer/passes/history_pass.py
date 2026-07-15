"""Frame history afterimages render pass."""

from __future__ import annotations

import cv2
import numpy as np

from animevision.renderer.passes.base_pass import BaseRenderPass
from animevision.renderer.post_fx_controller import PostFxController


class HistoryPass(BaseRenderPass):
    """Circular buffer pass that composites past frames for a trail/afterimage effect.

    Maintains preallocated buffers at preset-determined resolution limits.
    """

    def __init__(self, size: tuple[int, int], post_fx: PostFxController) -> None:
        """Create the history pass.

        Args:
            size: Screen size as (width, height).
            post_fx: PostFxController reference.
        """
        super().__init__(size)
        self.post_fx = post_fx

        # Preallocate maximum possible buffers (based on cinematic maximums)
        self._max_history = 12
        # Performance/balanced scales down the resolution to save memory and CPU
        self._max_width = self.width
        self._max_height = self.height

        # Preallocate list of buffers at full size (will slice down according to preset)
        self._buffers = [
            np.zeros((self._max_height, self._max_width, 3), dtype=np.uint8)
            for _ in range(self._max_history)
        ]

        self._write_index = 0
        self._count = 0
        self._active_shape = (0, 0, 0)

        # Preallocated temp resize buffer
        self._resized_temp = np.zeros_like(self._buffers[0])
        self._accum_temp = np.zeros((self.height, self.width, 3), dtype=np.uint8)

    def process(self, frame_bgr: np.ndarray, overlay_rgba: np.ndarray, dt: float) -> np.ndarray:
        """Store the current frame in the circular buffer and blend historic frames."""
        del overlay_rgba, dt
        preset = self.post_fx.preset
        length = self.post_fx.trail_length

        # 1. Resolve limits based on quality preset
        if preset == "performance":
            limit_len = min(length, 3)
            scale = 0.25
        elif preset == "balanced":
            limit_len = min(length, 6)
            scale = 0.5
        else:  # cinematic
            limit_len = min(length, 12)
            scale = 1.0

        if limit_len <= 0:
            self._count = 0
            self._write_index = 0
            self._active_shape = (0, 0, 0)
            return frame_bgr

        # Resolution limits
        scaled_w = int(self.width * scale)
        scaled_h = int(self.height * scale)
        active_shape = (limit_len, scaled_w, scaled_h)
        if active_shape != self._active_shape:
            self._write_index = 0
            self._count = 0
            self._active_shape = active_shape

        # 2. Write current frame to circular buffer
        # Slice target preallocated buffer to fit scaled size
        target_buf = self._buffers[self._write_index][:scaled_h, :scaled_w]
        cv2.resize(frame_bgr, (scaled_w, scaled_h), dst=target_buf, interpolation=cv2.INTER_AREA)

        # Advance write index
        self._write_index = (self._write_index + 1) % limit_len
        self._count = min(self._count + 1, limit_len)

        # 3. Blend afterimages
        np.copyto(self._accum_temp, frame_bgr)
        decay = self.post_fx.trail_decay

        # Traverse backward through history
        for i in range(1, self._count):
            idx = (self._write_index - 1 - i) % limit_len
            hist_frame = self._buffers[idx][:scaled_h, :scaled_w]

            # Interpolate weight
            weight = (decay ** i) * 0.4

            # Resize historic frame to full resolution
            resized = cv2.resize(
                hist_frame,
                (self.width, self.height),
                dst=self._resized_temp,
                interpolation=cv2.INTER_LINEAR,
            )
            cv2.addWeighted(self._accum_temp, 1.0, resized, weight, 0, dst=self._accum_temp)

        return self._accum_temp
