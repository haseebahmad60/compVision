"""Abstract base class for visual effects."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

__all__ = ["BaseEffect"]


class BaseEffect(ABC):
    """Base interface for all overlay-drawn visual effects."""

    @abstractmethod
    def update(self, dt: float) -> None:
        """Update internal state/simulation.

        Args:
            dt: Time elapsed since the last frame in seconds.
        """
        pass

    @abstractmethod
    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render the effect onto the transparent RGBA overlay canvas.

        Args:
            overlay_rgba: Preallocated (height, width, 4) numpy array.
        """
        pass

    @abstractmethod
    def finished(self) -> bool:
        """Return True if the effect is complete and can be cleaned up."""
        pass
