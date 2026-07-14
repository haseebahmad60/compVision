"""Abstract base class for all post-processing render passes."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class BaseRenderPass(ABC):
    """Abstract base class for a single rendering/post-processing pass.

    All passes are preallocated at startup and reuse buffers for allocation stability.
    """

    def __init__(self, size: tuple[int, int]) -> None:
        """Create the render pass with target resolution.

        Args:
            size: Screen size as (width, height).
        """
        self.width, self.height = size

    @abstractmethod
    def process(self, frame_bgr: np.ndarray, overlay_rgba: np.ndarray, dt: float) -> np.ndarray:
        """Run post-processing on the BGR frame and return the result.

        Args:
            frame_bgr: Current composited BGR frame (H, W, 3).
            overlay_rgba: Current transparent overlay frame (H, W, 4).
            dt: Frame delta time in seconds.

        Returns:
            The processed BGR frame (either in-place modified or from a preallocated buffer).
        """
        pass
