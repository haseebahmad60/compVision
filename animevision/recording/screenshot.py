"""Lossless screenshot export."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

__all__ = ["save_screenshot"]


def save_screenshot(frame: np.ndarray, path: str | Path) -> Path:
    """Save a BGR frame as PNG and return the resolved output path."""
    if frame.ndim != 3 or frame.shape[2] != 3:
        raise ValueError("screenshot frame must have shape (height, width, 3)")
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output), frame):
        raise RuntimeError(f"could not save screenshot to {output}")
    return output
