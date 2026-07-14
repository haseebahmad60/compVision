"""Shockwave ripple refraction render pass."""

from __future__ import annotations

import cv2
import numpy as np

from animevision.renderer.passes.base_pass import BaseRenderPass
from animevision.renderer.post_fx_controller import PostFxController


class ShockwavePass(BaseRenderPass):
    """Shockwave pass that distorts pixels radially outward around an expanding center.

    Computes maps at lower resolution and resizes to preserve performance.
    """

    def __init__(self, size: tuple[int, int], post_fx: PostFxController) -> None:
        """Create the shockwave pass.

        Args:
            size: Screen size as (width, height).
            post_fx: PostFxController reference.
        """
        super().__init__(size)
        self.post_fx = post_fx

        # Maps for cv2.remap
        self._map_x = np.zeros((self.height, self.width), dtype=np.float32)
        self._map_y = np.zeros((self.height, self.width), dtype=np.float32)
        self._dest_buffer = np.zeros((self.height, self.width, 3), dtype=np.uint8)

        # Full resolution base grids
        grid_x, grid_y = np.meshgrid(np.arange(self.width), np.arange(self.height))
        self._init_map_x = grid_x.astype(np.float32)
        self._init_map_y = grid_y.astype(np.float32)

        # Downsample parameters (4x downsample)
        self._downsample = 4
        self._small_width = self.width // self._downsample
        self._small_height = self.height // self._downsample

        small_x, small_y = np.meshgrid(np.arange(self._small_width), np.arange(self._small_height))
        self._small_grid_x = small_x.astype(np.float32)
        self._small_grid_y = small_y.astype(np.float32)

        # Small displacement maps
        self._small_map_x = np.zeros((self._small_height, self._small_width), dtype=np.float32)
        self._small_map_y = np.zeros((self._small_height, self._small_width), dtype=np.float32)

    def process(self, frame_bgr: np.ndarray, overlay_rgba: np.ndarray, dt: float) -> np.ndarray:
        """Calculate displacement maps and distort the BGR frame using cv2.remap."""
        del overlay_rgba, dt
        refraction = self.post_fx.shockwave_refraction
        radius = self.post_fx.shockwave_radius

        if refraction <= 0.1 or radius <= 0.0 or radius >= self.post_fx.shockwave_max_radius:
            return frame_bgr

        # Center in small scale
        cx = self.post_fx.shockwave_center[0] / self._downsample
        cy = self.post_fx.shockwave_center[1] / self._downsample
        r = radius / self._downsample
        w = self.post_fx.shockwave_thickness / self._downsample

        # Vectorized displacement calculation
        dx = self._small_grid_x - cx
        dy = self._small_grid_y - cy
        dist = np.hypot(dx, dy)
        dist = np.where(dist < 1e-5, 1e-5, dist)

        # Inside shockwave bounds
        # Displacement factor peaks at the shockwave boundary
        half_w = w * 0.5
        diff = dist - r
        mask = np.abs(diff) < half_w

        # Sinusoidal displacement wave
        factor = np.zeros_like(dist)
        factor[mask] = np.sin((diff[mask] / half_w) * (np.pi * 0.5)) * refraction

        shift_x = (dx / dist) * factor
        shift_y = (dy / dist) * factor

        # Add displacement to base grids
        np.add(self._small_grid_x, shift_x, dst=self._small_map_x)
        np.add(self._small_grid_y, shift_y, dst=self._small_map_y)

        # Upscale maps back to full resolution
        cv2.resize(
            self._small_map_x,
            (self.width, self.height),
            dst=self._map_x,
            interpolation=cv2.INTER_LINEAR,
        )
        cv2.resize(
            self._small_map_y,
            (self.width, self.height),
            dst=self._map_y,
            interpolation=cv2.INTER_LINEAR,
        )

        # Scale coordinate values back up
        self._map_x *= self._downsample
        self._map_y *= self._downsample

        cv2.remap(
            frame_bgr,
            self._map_x,
            self._map_y,
            interpolation=cv2.INTER_LINEAR,
            dst=self._dest_buffer,
            borderMode=cv2.BORDER_REPLICATE,
        )
        return self._dest_buffer
