"""Emissive Gaussian bloom render pass."""

from __future__ import annotations

import cv2
import numpy as np

from animevision.renderer.passes.base_pass import BaseRenderPass
from animevision.renderer.post_fx_controller import PostFxController


class BloomPass(BaseRenderPass):
    """Gaussian bloom pass that isolates emissive overlay colors and blurs them back into the frame.

    Uses downsampled preallocated buffers for memory stability.
    """

    def __init__(
        self,
        size: tuple[int, int],
        post_fx: PostFxController,
        *,
        enabled: bool = True,
        strength: float = 0.75,
        passes: int = 2,
        downsample: int = 4,
    ) -> None:
        """Create the bloom pass.

        Args:
            size: Screen size as (width, height).
            post_fx: PostFxController reference.
            enabled: Initial enabled state.
            strength: Bloom intensity multiplier.
            passes: Number of blur passes.
            downsample: Downsample ratio for blur buffer.
        """
        super().__init__(size)
        self.post_fx = post_fx
        self.enabled = enabled
        self.strength = strength
        self.passes = passes
        self.downsample = downsample

        small_width = max(1, self.width // downsample)
        small_height = max(1, self.height // downsample)
        self._small_emissive = np.zeros((small_height, small_width, 3), dtype=np.uint8)
        self._small_glow = np.zeros_like(self._small_emissive)
        self._small_blurred = np.zeros_like(self._small_emissive)
        self._glow = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        self._emissive = np.zeros((self.height, self.width, 3), dtype=np.uint8)

    def process(self, frame_bgr: np.ndarray, overlay_rgba: np.ndarray, dt: float) -> np.ndarray:
        """Extract overlay colors, downsize, blur, upscale, and add to frame_bgr."""
        del dt
        # Dynamically check quality presets
        preset = self.post_fx.preset
        enabled = self.enabled
        passes = self.passes

        if preset == "performance":
            enabled = False
        elif preset == "balanced":
            passes = 1

        if not enabled:
            return frame_bgr

        alpha = overlay_rgba[:, :, 3]
        if not np.any(alpha):
            return frame_bgr

        overlay_color = overlay_rgba[:, :, :3]
        # Copy overlay colors to emissive buffer (where alpha > 0)
        cv2.bitwise_and(overlay_color, cv2.merge((alpha, alpha, alpha)), dst=self._emissive)

        small_size = (self._small_emissive.shape[1], self._small_emissive.shape[0])
        cv2.resize(
            self._emissive,
            small_size,
            dst=self._small_emissive,
            interpolation=cv2.INTER_AREA,
        )

        self._small_glow.fill(0)
        for pass_index in range(passes):
            kernel = 5 + pass_index * 4
            cv2.GaussianBlur(
                self._small_emissive,
                (kernel, kernel),
                0,
                dst=self._small_blurred,
            )
            weight = self.strength / (pass_index + 1)
            cv2.addWeighted(
                self._small_glow,
                1.0,
                self._small_blurred,
                weight,
                0,
                dst=self._small_glow,
            )

        cv2.resize(
            self._small_glow,
            (self.width, self.height),
            dst=self._glow,
            interpolation=cv2.INTER_LINEAR,
        )
        cv2.addWeighted(frame_bgr, 1.0, self._glow, 1.0, 0, dst=frame_bgr)
        return frame_bgr
