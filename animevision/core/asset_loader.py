"""Asset loading helpers for images, sounds, and per-asset YAML config."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import yaml

__all__ = ["AssetLoader"]


class AssetLoader:
    """Load assets from the project ``assets`` directory."""

    def __init__(self, root: str = "assets") -> None:
        """Create an asset loader rooted at ``root``."""
        self.root = Path(root)
        self._image_cache: dict[str, np.ndarray] = {}

    def image(self, name: str) -> np.ndarray:
        """Load an image as BGR/BGRA and cache it by name."""
        import cv2

        if name in self._image_cache:
            return self._image_cache[name]

        path = self._resolve(name, "textures")
        image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if image is None:
            raise FileNotFoundError(path)
        self._image_cache[name] = image
        return image

    def sound_path(self, name: str) -> str:
        """Return the filesystem path to a sound asset."""
        return str(self._resolve(name, "sounds"))

    def config(self, name: str) -> dict[str, Any]:
        """Load a YAML config asset."""
        path = self._resolve(name, "configs")
        with path.open("r", encoding="utf-8") as file:
            loaded = yaml.safe_load(file) or {}
        if not isinstance(loaded, dict):
            raise ValueError(f"{path} must contain a YAML mapping")
        return loaded

    def _resolve(self, name: str, subdir: str) -> Path:
        path = self.root / subdir / name
        if not path.exists():
            raise FileNotFoundError(path)
        return path
