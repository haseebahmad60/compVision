"""Common vision tracker contracts and dataclasses."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, TypeVar, runtime_checkable

from animevision.core.frame_pipeline import FrameContext

__all__ = ["BaseTracker", "Landmark"]

R = TypeVar("R")


@runtime_checkable
class BaseTracker(Protocol[R]):
    """Protocol implemented by all frame trackers."""

    def update(self, ctx: FrameContext) -> R:
        """Process a frame and return tracker-specific result data."""
        ...


@dataclass
class Landmark:
    """Plain landmark DTO used outside the MediaPipe boundary."""

    x: float
    y: float
    z: float
    visibility: float = 1.0
