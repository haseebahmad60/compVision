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


def pytest_configure(config: pytest.Config) -> None:
    """Make pytest temp and cache handling robust on Windows."""
    import os
    import sys
    import tempfile
    from pathlib import Path

    if sys.platform.startswith("win"):
        system_temp = tempfile.gettempdir()

        # Override basetemp to avoid WinError 5 in workspace root
        config.option.basetemp = str(Path(system_temp) / f"animevision_pytest_tmp_{os.getpid()}")

        # Override cache_dir options to avoid WinError 5 in workspace root
        if hasattr(config.option, "cache_dir"):
            config.option.cache_dir = str(Path(system_temp) / "animevision_pytest_cache")
        config.inicfg["cache_dir"] = str(Path(system_temp) / "animevision_pytest_cache")
