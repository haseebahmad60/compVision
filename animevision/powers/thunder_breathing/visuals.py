"""Deterministic layered lightning rendering supporting variant styles."""

from __future__ import annotations

import math
import random
from typing import Any

import cv2
import numpy as np

from animevision.renderer.effects.glows import radial_glow

__all__ = ["ThunderVisuals"]


class ThunderVisuals:
    """Draw a bright segmented strike with branching secondary bolts and speed lines."""

    def __init__(self, settings: dict[str, Any]) -> None:
        """Allocate stable point buffers for the maximum possible bolts and segments."""
        self._settings = settings

        # Preallocate maximum bounds (12 bolts, 12 segments = 13 points each)
        self._max_bolts = 12
        self._max_segments = 12
        self._point_buffers = np.zeros(
            (self._max_bolts, self._max_segments + 1, 1, 2), dtype=np.int32
        )
        self._curves = tuple((self._point_buffers[index],) for index in range(self._max_bolts))

    def charge(self, overlay: np.ndarray, origin: tuple[int, int], progress: float) -> None:
        """Draw a pulsing electric wrist aura during pose hold."""
        radius = int(self.number("aura_radius") * (0.35 + progress * 0.65))
        color = self.color("lightning_color")

        # Neon blue/cyan backing
        radial_glow(overlay, origin, radius, color, 0.45 + progress * 0.5)

        # Outer electric sparks / lines
        for index in range(4):
            angle = progress * math.tau * 3.0 + index * math.tau / 4.0
            end = (
                int(origin[0] + math.cos(angle) * radius),
                int(origin[1] + math.sin(angle) * radius),
            )
            cv2.line(
                overlay,
                origin,
                end,
                (255, 255, 255, int(120 + progress * 135)),
                2,
                cv2.LINE_AA,
            )

    def strike(
        self,
        overlay: np.ndarray,
        origin: tuple[int, int],
        direction: tuple[float, float],
        age: float,
        variant: str = "thunderclap",
        preset: str = "balanced",
    ) -> None:
        """Draw lightning paths from stable trigonometric jitter based on variant and preset caps."""
        # 1. Determine caps based on quality preset
        if preset == "performance":
            max_b = 3
            segments = 6
        elif preset == "balanced":
            max_b = 6
            segments = 8
        else:  # cinematic
            max_b = 12
            segments = 12

        # 2. Determine active bolts based on variant
        if variant == "thunderclap":
            active_bolts = min(1, max_b)
            base_width = 7
        elif variant == "sixfold":
            active_bolts = min(6, max_b)
            base_width = 5
        elif variant == "eightfold":
            active_bolts = min(8, max_b)
            base_width = 4
        else:  # godspeed
            active_bolts = min(12, max_b)
            base_width = 4

        # Colors BGR
        lightning_color = self.color("lightning_color")
        core_color = self.color("core_color")
        edge_glow_color = (255, 50, 0)  # Blue edge glow backing

        # 3. Draw speed lines for Godspeed or Eightfold
        if variant in ("eightfold", "godspeed") and preset != "performance":
            self._draw_speed_lines(overlay, origin, direction, active_bolts)

        # 4. Generate points and draw lightning passes
        for bolt in range(active_bolts):
            self._points(origin, direction, age, bolt, segments)
            width = max(1, base_width - bolt // 4)

            # Sliced curve for this bolt up to configured segments
            curve = (self._point_buffers[bolt, :segments + 1],)

            # Pass A: Blue edge glow backing (if cinematic/balanced)
            if preset != "performance":
                cv2.polylines(overlay, curve, False, (*edge_glow_color, 70), width * 6, cv2.LINE_AA)

            # Pass B: Lightning main body (yellow/gold)
            cv2.polylines(overlay, curve, False, (*lightning_color, 210), width * 3, cv2.LINE_AA)

            # Pass C: White hot core
            cv2.polylines(overlay, curve, False, (*core_color, 255), max(1, width // 2), cv2.LINE_AA)

        # Draw source impact flash glow
        radial_glow(overlay, origin, int(self.number("aura_radius") * 1.5), lightning_color, 0.95)

    def _points(
        self,
        origin: tuple[int, int],
        direction: tuple[float, float],
        age: float,
        bolt: int,
        segments: int,
    ) -> np.ndarray:
        length = self.number("bolt_length")
        jitter = self.number("bolt_jitter")
        normal = (-direction[1], direction[0])
        points = self._point_buffers[bolt]

        for index in range(segments + 1):
            progress = index / segments
            taper = math.sin(progress * math.pi)

            # Oscillate jitter over time
            offset = math.sin(index * 5.73 + bolt * 3.1 + age * 45.0) * jitter * taper
            # Fan out secondary bolts
            spread = (bolt - (self._max_bolts - 1) * 0.5) * 0.012 * length * progress

            points[index, 0, 0] = int(
                origin[0] + direction[0] * length * progress + normal[0] * (offset + spread)
            )
            points[index, 0, 1] = int(
                origin[1] + direction[1] * length * progress + normal[1] * (offset + spread)
            )
        return points

    def _draw_speed_lines(
        self,
        overlay: np.ndarray,
        origin: tuple[int, int],
        direction: tuple[float, float],
        count: int,
    ) -> None:
        """Draw cinematic speed lines parallel to the lightning strike."""
        height, width = overlay.shape[:2]
        normal = (-direction[1], direction[0])

        for i in range(count * 2):
            # Spread speed lines vertically
            offset = (i - count) * 45.0 + random.uniform(-10.0, 10.0)

            # Start/end lines parallel to direction
            start_x = int(origin[0] + normal[0] * offset - direction[0] * 200.0)
            start_y = int(origin[1] + normal[1] * offset - direction[1] * 200.0)
            end_x = int(origin[0] + normal[0] * offset + direction[0] * width)
            end_y = int(origin[1] + normal[1] * offset + direction[1] * height)

            cv2.line(overlay, (start_x, start_y), (end_x, end_y), (255, 255, 255, 35), 1, cv2.LINE_AA)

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
