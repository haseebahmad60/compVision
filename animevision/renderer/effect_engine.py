"""Visual effects compositor."""

from __future__ import annotations

import cv2
import numpy as np

from animevision.renderer.passes import (
    BloomPass,
    CameraTransformPass,
    ChromaticPass,
    FlashVignettePass,
    GradingPass,
    HistoryPass,
    ShockwavePass,
)
from animevision.renderer.post_fx_controller import PostFxController

__all__ = ["EffectEngine"]


class EffectEngine:
    """Manages the transparent effects overlay and composites it onto camera frames."""

    def __init__(
        self,
        size: tuple[int, int],
        *,
        post_fx: PostFxController | None = None,
        bloom_enabled: bool = False,
        bloom_strength: float = 0.75,
        bloom_passes: int = 2,
        bloom_downsample: int = 4,
    ) -> None:
        """Create the effect engine with the given resolution.

        Args:
            size: Screen size as (width, height).
            post_fx: Shared PostFxController.
            bloom_enabled: Bloom setting override.
            bloom_strength: Bloom strength override.
            bloom_passes: Bloom passes override.
            bloom_downsample: Bloom downsample override.
        """
        self.width, self.height = size
        # Pre-allocate overlay in RGBA format (height, width, 4)
        self.overlay_rgba = np.zeros((self.height, self.width, 4), dtype=np.uint8)

        self._alpha_bgr = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        self._inverse_alpha_bgr = np.zeros_like(self._alpha_bgr)
        self._overlay_term = np.zeros_like(self._alpha_bgr)
        self._frame_term = np.zeros_like(self._alpha_bgr)
        self._composite = np.zeros((self.height, self.width, 3), dtype=np.uint8)

        self.post_fx = post_fx if post_fx is not None else PostFxController()

        # Initialize the render pass chain in the exact composition order:
        # composition -> distortion/shockwave -> history/afterimages -> bloom -> chromatic separation -> grading -> flash/vignette -> camera transform.
        self._passes = [
            ShockwavePass((self.width, self.height), self.post_fx),
            HistoryPass((self.width, self.height), self.post_fx),
            BloomPass(
                (self.width, self.height),
                self.post_fx,
                enabled=bloom_enabled,
                strength=bloom_strength,
                passes=bloom_passes,
                downsample=bloom_downsample,
            ),
            ChromaticPass((self.width, self.height), self.post_fx),
            GradingPass((self.width, self.height), self.post_fx),
            FlashVignettePass((self.width, self.height), self.post_fx),
            CameraTransformPass((self.width, self.height), self.post_fx),
        ]

    def clear_overlay(self) -> None:
        """Reset the overlay to fully transparent."""
        self.overlay_rgba.fill(0)

    def compose(self, frame_bgr: np.ndarray, dt: float = 0.033) -> np.ndarray:
        """Composite the transparent overlay onto a camera BGR frame and run post-processing passes.

        Using vectorized NumPy slicing for high performance and preallocated buffers.
        """
        # 1. Base Composition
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
        cv2.multiply(
            frame_bgr,
            self._inverse_alpha_bgr,
            dst=self._frame_term,
            scale=1.0 / 255.0,
            dtype=cv2.CV_8U,
        )
        cv2.add(self._overlay_term, self._frame_term, dst=self._composite)

        # 2. Run Render Pass Chain
        current_frame = self._composite
        for r_pass in self._passes:
            current_frame = r_pass.process(current_frame, self.overlay_rgba, dt)

        return current_frame
