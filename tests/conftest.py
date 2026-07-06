"""Shared pytest helpers for M1."""

from __future__ import annotations

import numpy as np
import pytest

from animevision.core.camera_manager import FakeCamera


@pytest.fixture
def synthetic_bgr() -> np.ndarray:
    """Return a tiny BGR frame with distinct left/right pixels."""
    frame = np.zeros((2, 3, 3), dtype=np.uint8)
    frame[:, 0] = (255, 0, 0)
    frame[:, 2] = (0, 0, 255)
    return frame


@pytest.fixture
def fake_camera() -> FakeCamera:
    """Return a deterministic fake camera."""
    return FakeCamera(width=64, height=48, fps=30)
