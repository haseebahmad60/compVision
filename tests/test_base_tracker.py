"""Tests for the BaseTracker protocol."""

from __future__ import annotations

from dataclasses import dataclass

from animevision.core.frame_pipeline import FrameContext
from animevision.vision.base_tracker import BaseTracker


@dataclass
class DummyTracker:
    """Small structural tracker used for protocol checks."""

    value: int = 1

    def update(self, ctx: FrameContext) -> int:
        """Return a fixed value."""
        return self.value


def test_base_tracker_is_runtime_checkable() -> None:
    """Implementers are recognized structurally at runtime."""
    assert isinstance(DummyTracker(), BaseTracker)
