"""Deterministic layered lightning rendering."""

from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np

from animevision.renderer.effects.glows import radial_glow

__all__ = ["ThunderVisuals"]


class ThunderVisuals:
    """Draw a bright segmented strike with bounded secondary bolts."""

    def __init__(self, settings: dict[str, Any]) -> None:
        """Allocate stable point buffers from the configured visual bounds."""
        self._settings = settings
        self._segments = max(2, int(self.number("bolt_segments")))
        self._bolt_count = max(1, int(self.number("bolt_count")))
        self._point_buffers = np.zeros(
            (self._bolt_count, self._segments + 1, 1, 2), dtype=np.int32
        )
        self._curves = tuple((self._point_buffers[index],) for index in range(self._bolt_count))

    def charge(self, overlay: np.ndarray, origin: tuple[int, int], progress: float) -> None:
        """Draw a pulsing wrist aura during pose hold."""
        radius = int(self.number("aura_radius") * (0.35 + progress * 0.65))
        color = self.color("lightning_color")
        radial_glow(overlay, origin, radius, color, 0.45 + progress * 0.5)
        for index in range(3):
            angle = progress * math.tau * 2.0 + index * math.tau / 3.0
            end = (
                int(origin[0] + math.cos(angle) * radius),
                int(origin[1] + math.sin(angle) * radius),
            )
            cv2.line(
                overlay,
                origin,
                end,
                (*color, int(90 + progress * 120)),
                1,
                cv2.LINE_AA,
            )

    def strike(
        self,
        overlay: np.ndarray,
        origin: tuple[int, int],
        direction: tuple[float, float],
        age: float,
    ) -> None:
        """Draw primary and secondary lightning paths from stable trigonometric jitter."""
        color = self.color("lightning_color")
        core = self.color("core_color")
        base_width = max(1, int(self.number("bolt_thickness")))
        for bolt in range(self._bolt_count):
            self._points(origin, direction, age, bolt)
            width = max(1, base_width - bolt // 3)
            curve = self._curves[bolt]
            cv2.polylines(overlay, curve, False, (*color, 80), width * 5, cv2.LINE_AA)
            cv2.polylines(overlay, curve, False, (*color, 220), width * 2, cv2.LINE_AA)
            cv2.polylines(overlay, curve, False, (*core, 255), width, cv2.LINE_AA)
        radial_glow(overlay, origin, int(self.number("aura_radius")), color, 1.0)

    def _points(
        self,
        origin: tuple[int, int],
        direction: tuple[float, float],
        age: float,
        bolt: int,
    ) -> np.ndarray:
        length = self.number("bolt_length")
        jitter = self.number("bolt_jitter")
        normal = (-direction[1], direction[0])
        points = self._point_buffers[bolt]
        for index in range(self._segments + 1):
            progress = index / self._segments
            taper = math.sin(progress * math.pi)
            offset = math.sin(index * 7.13 + bolt * 2.7 + age * 31.0) * jitter * taper
            spread = (bolt - (self._bolt_count - 1) * 0.5) * 0.018 * length * progress
            points[index, 0, 0] = int(
                origin[0] + direction[0] * length * progress + normal[0] * (offset + spread)
            )
            points[index, 0, 1] = int(
                origin[1] + direction[1] * length * progress + normal[1] * (offset + spread)
            )
        return points

    def number(self, name: str) -> float:
        """Return a numeric visual setting."""
        value = self._settings.get(name, 0.0)
        return float(value) if isinstance(value, int | float) else 0.0

    def color(self, name: str) -> tuple[int, int, int]:
        """Return a clamped BGR visual setting."""
        value = self._settings.get(name, [255, 255, 255])
        if isinstance(value, list) and len(value) == 3:
            return tuple(int(max(0, min(255, channel))) for channel in value)
        return 255, 255, 255
