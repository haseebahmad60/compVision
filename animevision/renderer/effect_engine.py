"""Visual effects compositor."""

from __future__ import annotations

import cv2
import numpy as np

__all__ = ["EffectEngine"]


class EffectEngine:
    """Manages the transparent effects overlay and composites it onto camera frames."""

    def __init__(
        self,
        size: tuple[int, int],
        *,
        bloom_enabled: bool = False,
        bloom_strength: float = 0.75,
        bloom_passes: int = 2,
        bloom_downsample: int = 4,
    ) -> None:
        """Create the effect engine with the given resolution.

        Args:
            size: Screen size as (width, height).
        """
        self.width, self.height = size
        # Pre-allocate overlay in RGBA format (height, width, 4)
        self.overlay_rgba = np.zeros((self.height, self.width, 4), dtype=np.uint8)
        self._bloom_enabled = bloom_enabled
        self._bloom_strength = bloom_strength
        self._bloom_passes = bloom_passes
        self._bloom_downsample = bloom_downsample
        small_size = (
            max(1, self.width // bloom_downsample),
            max(1, self.height // bloom_downsample),
        )
        self._small_emissive = np.zeros((small_size[1], small_size[0], 3), dtype=np.uint8)
        self._small_glow = np.zeros_like(self._small_emissive)
        self._small_blurred = np.zeros_like(self._small_emissive)
        self._glow = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        self._alpha_bgr = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        self._inverse_alpha_bgr = np.zeros_like(self._alpha_bgr)
        self._overlay_term = np.zeros_like(self._alpha_bgr)
        self._frame_term = np.zeros_like(self._alpha_bgr)
        self._emissive = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        self._composite = np.zeros_like(self._emissive)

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
        alpha = self.overlay_rgba[:, :, 3]
        cv2.merge((alpha, alpha, alpha), dst=self._alpha_bgr)
        cv2.subtract(255, self._alpha_bgr, dst=self._inverse_alpha_bgr)
        cv2.multiply(
            overlay_color,
            self._alpha_bgr,
            dst=self._overlay_term,
            scale=1.0 / 255.0,
            dtype=cv2.CV_8U,
        )
        if self._bloom_enabled:
            np.copyto(self._emissive, self._overlay_term)
        cv2.multiply(
            frame_bgr,
            self._inverse_alpha_bgr,
            dst=self._frame_term,
            scale=1.0 / 255.0,
            dtype=cv2.CV_8U,
        )
        cv2.add(self._overlay_term, self._frame_term, dst=self._composite)
        if self._bloom_enabled and np.any(self.overlay_rgba[:, :, 3]):
            self._apply_bloom(self._composite)
        return self._composite

    def _apply_bloom(
        self,
        frame_bgr: np.ndarray,
    ) -> None:
        """Add a low-resolution emissive glow without allocating full-frame buffers."""
        small_size = (self._small_emissive.shape[1], self._small_emissive.shape[0])
        cv2.resize(
            self._emissive,
            small_size,
            dst=self._small_emissive,
            interpolation=cv2.INTER_AREA,
        )
        self._small_glow.fill(0)
        for pass_index in range(self._bloom_passes):
            kernel = 5 + pass_index * 4
            cv2.GaussianBlur(
                self._small_emissive,
                (kernel, kernel),
                0,
                dst=self._small_blurred,
            )
            weight = self._bloom_strength / (pass_index + 1)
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
