"""Preallocated persistent drawing surface and adaptive point smoothing."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import cv2
import numpy as np

from animevision.utils.filters import OneEuroFilter

if TYPE_CHECKING:
    from animevision.renderer.particles import ParticleSystem

__all__ = ["MagicDrawingSurface"]


class MagicDrawingSurface:
    """Own persistent/fade buffers and per-hand coordinate filters."""

    def __init__(self, size: tuple[int, int], settings: dict[str, Any]) -> None:
        """Allocate both full-resolution buffers exactly once."""
        width, height = size
        self.canvas = np.zeros((height, width, 4), dtype=np.uint8)
        self._fade_canvas = np.zeros_like(self.canvas)
        self._fade_alpha = np.zeros((height, width), dtype=np.uint8)
        self._settings = settings
        self._filters: dict[str, tuple[OneEuroFilter, OneEuroFilter]] = {}

    def smooth(
        self, key: str, point: tuple[int, int], dt: float
    ) -> tuple[float, float]:
        """Adaptively smooth one hand's raw fingertip pixel coordinates."""
        filters = self._filters.get(key)
        if filters is None:
            filters = (
                OneEuroFilter(
                    self.number("smooth_mincutoff"),
                    self.number("smooth_beta"),
                    self.number("smooth_dcutoff"),
                ),
                OneEuroFilter(
                    self.number("smooth_mincutoff"),
                    self.number("smooth_beta"),
                    self.number("smooth_dcutoff"),
                ),
            )
            self._filters[key] = filters
        return filters[0].filter(float(point[0]), dt), filters[1].filter(float(point[1]), dt)

    def forget(self, key: str) -> None:
        """Drop smoothing state when a hand leaves tracking."""
        self._filters.pop(key, None)

    def segment(self, start: tuple[float, float], end: tuple[float, float]) -> None:
        """Paint glow, body, and white core layers into the persistent canvas."""
        p1 = (int(start[0]), int(start[1]))
        p2 = (int(end[0]), int(end[1]))
        color = self.color("drawing_color")
        core = self.color("core_color")
        cv2.line(
            self.canvas,
            p1,
            p2,
            (*color, int(self.number("glow_alpha"))),
            int(self.number("glow_thickness")),
            cv2.LINE_AA,
        )
        cv2.line(
            self.canvas,
            p1,
            p2,
            (*color, 245),
            int(self.number("drawing_thickness")),
            cv2.LINE_AA,
        )
        cv2.line(
            self.canvas,
            p1,
            p2,
            (*core, 255),
            max(1, int(self.number("drawing_thickness")) // 3),
            cv2.LINE_AA,
        )

    def composite(self, overlay: np.ndarray, fade: float = 1.0) -> None:
        """Merge persistent pixels into an overlay, optionally with clear fade."""
        source = self.canvas
        if fade < 1.0:
            np.copyto(self._fade_canvas, self.canvas)
            np.multiply(
                self.canvas[:, :, 3],
                fade,
                out=self._fade_alpha,
                casting="unsafe",
            )
            self._fade_canvas[:, :, 3] = self._fade_alpha
            source = self._fade_canvas
        np.maximum(overlay, source, out=overlay)

    def spawn_sparks(
        self,
        particles: ParticleSystem,
        point: tuple[float, float],
        count: int,
        stroke_count: int,
    ) -> None:
        """Emit a bounded deterministic sparkle cluster around the active pen."""
        color = self.color("drawing_color")
        for index in range(count):
            angle = stroke_count * 0.73 + index * 2.399
            speed = self.number("spark_speed")
            particles.spawn(
                point[0],
                point[1],
                math.cos(angle) * speed,
                math.sin(angle) * speed,
                self.number("spark_lifetime"),
                color,
                self.number("spark_size"),
                fade=True,
            )

    def reset(self) -> None:
        """Clear all paint and smoothing state without reallocating buffers."""
        self.canvas.fill(0)
        self._filters.clear()

    def number(self, name: str) -> float:
        """Return a numeric surface setting."""
        value = self._settings.get(name, 0.0)
        return float(value) if isinstance(value, int | float) else 0.0

    def color(self, name: str) -> tuple[int, int, int]:
        """Return a clamped BGR surface setting."""
        value = self._settings.get(name, [255, 255, 255])
        if isinstance(value, list) and len(value) == 3:
            return tuple(int(max(0, min(255, channel))) for channel in value)
        return 255, 255, 255
