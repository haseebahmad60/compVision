"""Persistent drawing surface with undo, eraser, palette, and energy pulse animations."""

from __future__ import annotations

import math
from bisect import bisect_right
from typing import TYPE_CHECKING, Any

import cv2
import numpy as np

from animevision.utils.filters import OneEuroFilter

if TYPE_CHECKING:
    from animevision.renderer.particles import ParticleSystem

__all__ = ["MagicDrawingSurface"]

# Default BGR neon palette used when configuration is incomplete.
PALETTE = (
    (255, 0, 255),    # Neon Pink
    (255, 255, 0),    # Neon Cyan
    (0, 255, 0),      # Neon Green
    (0, 255, 255),    # Neon Yellow
    (180, 0, 255),    # Neon Purple
)


class MagicDrawingSurface:
    """Persistent air-drawing canvas with stroke history management."""

    def __init__(self, size: tuple[int, int], settings: dict[str, Any]) -> None:
        """Allocate drawing and fade buffers once."""
        self.width, self.height = size
        self.canvas = np.zeros((self.height, self.width, 4), dtype=np.uint8)
        self._fade_canvas = np.zeros_like(self.canvas)
        self._fade_alpha = np.zeros((self.height, self.width), dtype=np.uint8)
        self._settings = settings
        configured_palette = settings.get("palette_colors", PALETTE)
        self.palette = tuple(tuple(int(channel) for channel in color) for color in configured_palette)
        self._filters: dict[str, tuple[OneEuroFilter, OneEuroFilter]] = {}

        # Stroke history and active tracking
        self.strokes: list[dict[str, Any]] = []
        self._active_points: list[tuple[float, float]] = []

        # Draw properties
        self.color_index = 0
        self.eraser_mode = False
        self._pulse_speed = self.number("pulse_speed")

    @property
    def current_color(self) -> tuple[int, int, int]:
        """Return the active BGR palette color."""
        return self.palette[self.color_index]

    def cycle_color(self) -> tuple[int, int, int]:
        """Switch to the next color in the palette."""
        self.color_index = (self.color_index + 1) % len(self.palette)
        return self.current_color

    def undo(self) -> bool:
        """Remove the last stroke and redraw the canvas. Return True if successful."""
        if not self.strokes:
            return False
        self.strokes.pop()
        self.redraw()
        return True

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

    def start_stroke(self) -> None:
        """Initialize active point accumulation."""
        self._active_points.clear()

    def append_stroke_point(
        self, point: tuple[float, float], dt: float, particles: ParticleSystem, stroke_count: int
    ) -> None:
        """Accumulate points in the active stroke, drawing and spawning sparks."""
        # Bounded stroke-point storage to prevent memory leaks
        if len(self._active_points) >= int(self.number("max_stroke_points")):
            return

        prev = self._active_points[-1] if self._active_points else None
        self._active_points.append(point)

        if prev is None:
            return

        # 1. Speed-sensitive thickness
        dist = math.dist(prev, point)
        speed = dist / max(1e-5, dt)
        base_thickness = self.number("drawing_thickness")
        # Thinner line when speed is high (max 0.001 sensitivity)
        thickness = max(2.0, base_thickness * (1.0 - min(0.75, speed * 0.0006)))

        # 2. Paint segment
        if self.eraser_mode:
            # Erase (write transparent 0)
            p1 = (int(prev[0]), int(prev[1]))
            p2 = (int(point[0]), int(point[1]))
            cv2.line(self.canvas, p1, p2, (0, 0, 0, 0), int(thickness * 3.5), cv2.LINE_AA)
            cv2.circle(self.canvas, p1, int(thickness * 1.75), (0, 0, 0, 0), -1, cv2.LINE_AA)
            cv2.circle(self.canvas, p2, int(thickness * 1.75), (0, 0, 0, 0), -1, cv2.LINE_AA)
        else:
            self.draw_segment(prev, point, self.current_color, thickness)

        # 3. Spawn sparks
        if not self.eraser_mode:
            rate = self.number("spark_rate")
            count = max(1, int(rate * dt * (1.0 + speed * 0.001)))
            self.spawn_sparks(particles, point, count, stroke_count)

    def end_stroke(self) -> list[tuple[float, float]]:
        """Commit active stroke to history and return the completed point list."""
        pts = list(self._active_points)
        if len(pts) >= 5:
            # Add to completed strokes history
            distances = [0.0]
            for index in range(1, len(pts)):
                distances.append(distances[-1] + math.dist(pts[index], pts[index - 1]))
            self.strokes.append({
                "points": pts,
                "distances": distances,
                "total_length": distances[-1],
                "color": self.current_color,
                "thickness": self.number("drawing_thickness"),
                "eraser": self.eraser_mode,
                "pulse_age": 0.0,
            })
            if len(self.strokes) > int(self.number("max_strokes")):
                self.strokes.pop(0)
                self.redraw()
        self._active_points.clear()
        return pts

    def draw_segment(
        self, start: tuple[float, float], end: tuple[float, float], color: tuple[int, int, int], thickness: float
    ) -> None:
        """Paint glow, body, and core layers with rounded joins."""
        p1 = (int(start[0]), int(start[1]))
        p2 = (int(end[0]), int(end[1]))
        core = self.color("core_color")
        glow_thick = int(thickness * (self.number("glow_thickness") / self.number("drawing_thickness")))

        # Round joins (circle caps on segments)
        # 1. Glow Layer
        cv2.line(self.canvas, p1, p2, (*color, int(self.number("glow_alpha"))), glow_thick, cv2.LINE_AA)
        cv2.circle(self.canvas, p1, glow_thick // 2, (*color, int(self.number("glow_alpha"))), -1, cv2.LINE_AA)
        cv2.circle(self.canvas, p2, glow_thick // 2, (*color, int(self.number("glow_alpha"))), -1, cv2.LINE_AA)

        # 2. Main Color Body
        cv2.line(self.canvas, p1, p2, (*color, 245), int(thickness), cv2.LINE_AA)
        cv2.circle(self.canvas, p1, int(thickness // 2), (*color, 245), -1, cv2.LINE_AA)
        cv2.circle(self.canvas, p2, int(thickness // 2), (*color, 245), -1, cv2.LINE_AA)

        # 3. White Core
        core_thick = max(1, int(thickness) // 3)
        cv2.line(self.canvas, p1, p2, (*core, 255), core_thick, cv2.LINE_AA)
        cv2.circle(self.canvas, p1, core_thick // 2, (*core, 255), -1, cv2.LINE_AA)
        cv2.circle(self.canvas, p2, core_thick // 2, (*core, 255), -1, cv2.LINE_AA)

    def redraw(self) -> None:
        """Clear canvas and reconstruct all strokes in history."""
        self.canvas.fill(0)
        for stroke in self.strokes:
            pts = stroke["points"]
            color = stroke["color"]
            thick = stroke["thickness"]
            is_eraser = stroke["eraser"]

            if len(pts) < 2:
                continue

            for i in range(1, len(pts)):
                p1 = pts[i - 1]
                p2 = pts[i]
                if is_eraser:
                    ip1 = (int(p1[0]), int(p1[1]))
                    ip2 = (int(p2[0]), int(p2[1]))
                    cv2.line(self.canvas, ip1, ip2, (0, 0, 0, 0), int(thick * 3.5), cv2.LINE_AA)
                    cv2.circle(self.canvas, ip1, int(thick * 1.75), (0, 0, 0, 0), -1, cv2.LINE_AA)
                    cv2.circle(self.canvas, ip2, int(thick * 1.75), (0, 0, 0, 0), -1, cv2.LINE_AA)
                else:
                    self.draw_segment(p1, p2, color, thick)

    def update_pulses(self, dt: float) -> None:
        """Age active pulses in completed strokes."""
        for stroke in self.strokes:
            if not stroke["eraser"]:
                stroke["pulse_age"] += dt

    def composite(self, overlay: np.ndarray, fade: float = 1.0) -> None:
        """Composite persistent drawings onto overlay and draw flowing energy pulses."""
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

        # Max composite to overlay
        np.maximum(overlay, source, out=overlay)

        # Draw flowing energy pulses on active non-erasing strokes
        if fade >= 0.95:
            self._draw_pulses(overlay)

    def _draw_pulses(self, overlay: np.ndarray) -> None:
        for stroke in self.strokes:
            if stroke["eraser"]:
                continue
            pts = stroke["points"]
            if len(pts) < 2:
                continue

            dists = stroke["distances"]
            total_len = stroke["total_length"]
            if total_len < 10.0:
                continue

            # Pulse distance along path
            pulse_dist = (stroke["pulse_age"] * self._pulse_speed) % total_len

            # Find point corresponding to pulse distance
            idx = min(len(dists) - 2, max(0, bisect_right(dists, pulse_dist) - 1))

            d0 = dists[idx]
            d1 = dists[idx + 1]
            if abs(d1 - d0) < 1e-6:
                pt = pts[idx]
            else:
                t = (pulse_dist - d0) / (d1 - d0)
                p0 = pts[idx]
                p1 = pts[idx + 1]
                pt = (p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1]))

            # Draw a bright glowing white core particle
            cx, cy = int(pt[0]), int(pt[1])
            if 0 <= cx < self.width and 0 <= cy < self.height:
                cv2.circle(overlay, (cx, cy), 6, (*stroke["color"], 220), -1, cv2.LINE_AA)
                cv2.circle(overlay, (cx, cy), 3, (255, 255, 255, 255), -1, cv2.LINE_AA)

    def spawn_sparks(
        self,
        particles: ParticleSystem,
        point: tuple[float, float],
        count: int,
        stroke_count: int,
    ) -> None:
        """Emit a bounded sparkle cluster around the drawing pen."""
        color = self.current_color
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
        """Clear all paint, strokes, and filters."""
        self.canvas.fill(0)
        self.strokes.clear()
        self._active_points.clear()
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
