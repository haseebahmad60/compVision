"""Persistent, smoothed air drawing on a private RGBA canvas."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import numpy as np

from animevision.core.events import GestureEndedEvent, GestureStartedEvent
from animevision.powers.base_power import BasePower
from animevision.powers.magic_drawing.canvas import MagicDrawingSurface
from animevision.powers.magic_drawing.gestures import (
    CLEAR_GESTURES,
    DRAW_GESTURE,
    HOVER_GESTURE,
)
from animevision.renderer.effects.glows import radial_glow
from animevision.utils.geometry import landmark_to_pixel

if TYPE_CHECKING:
    from animevision.core.events import Event
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["MagicDrawingPower"]

_INDEX_TIP = 8


class MagicDrawingPower(BasePower):
    """Paint persistent neon strokes using a pointing index finger."""

    name = "magic_drawing"
    display_name = "Magic Drawing"
    version = "1.0.0"
    min_api = 1
    needs_hands = True
    needs_pose = False

    def __init__(self) -> None:
        """Create drawing state; full-size buffers are deferred until setup."""
        super().__init__()
        self._surface: MagicDrawingSurface | None = None
        self._cfg: dict[str, Any] = {}
        self._drawing_hands: set[str] = set()
        self._hover_hands: set[str] = set()
        self._last_points: dict[str, tuple[float, float]] = {}
        self._cursor_points: dict[str, tuple[int, int]] = {}
        self._clear_age = 0.0
        self._clearing = False
        self._stroke_count = 0
        self._spark_budget = 0.0

    @property
    def canvas(self) -> np.ndarray | None:
        """Expose the private canvas read-only for tests and diagnostics."""
        return self._surface.canvas if self._surface is not None else None

    def setup(self, ctx: PowerContext) -> None:
        """Allocate persistent surfaces once and subscribe to gesture events."""
        super().setup(ctx)
        keys = (
            "drawing_color",
            "core_color",
            "drawing_thickness",
            "glow_thickness",
            "glow_alpha",
            "minimum_point_distance",
            "interpolation_distance",
            "max_interpolation_steps",
            "smooth_mincutoff",
            "smooth_beta",
            "smooth_dcutoff",
            "clear_duration",
            "cursor_radius",
            "cursor_rings",
            "spark_rate",
            "spark_lifetime",
            "spark_speed",
            "spark_size",
        )
        self._cfg = {key: self._config(key, 0.0) for key in keys}
        self._surface = MagicDrawingSurface(ctx.frame_size, self._cfg)
        self._reset_interaction()
        ctx.events.subscribe(GestureStartedEvent, self._on_gesture_started)
        ctx.events.subscribe(GestureEndedEvent, self._on_gesture_ended)

    def teardown(self) -> None:
        """Unsubscribe and release full-resolution private surfaces."""
        if self.ctx:
            self.ctx.events.unsubscribe(GestureStartedEvent, self._on_gesture_started)
            self.ctx.events.unsubscribe(GestureEndedEvent, self._on_gesture_ended)
        self._surface = None
        self._reset_interaction()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Smooth fingertips, interpolate strokes, and advance clear animation."""
        del pose
        step = max(0.0, dt)
        if self._clearing:
            self._clear_age += step
            if self._clear_age >= self._number("clear_duration"):
                if self._surface is not None:
                    self._surface.reset()
                self._clearing = False
                self._clear_age = 0.0
            return

        visible: set[str] = set()
        for hand in hands:
            if not hand.detected or len(hand.landmarks) <= _INDEX_TIP or self.ctx is None:
                continue
            key = hand.handedness
            visible.add(key)
            width, height = self.ctx.frame_size
            raw = landmark_to_pixel(hand.landmarks[_INDEX_TIP], width, height)
            if self._surface is None:
                continue
            point = self._surface.smooth(key, raw, step)
            self._cursor_points[key] = (int(point[0]), int(point[1]))
            if key in self._drawing_hands:
                self._append_point(key, point)
                self._spawn_sparks(point, step)

        for key in set(self._cursor_points) - visible:
            self._cursor_points.pop(key, None)
            self._last_points.pop(key, None)
            if self._surface:
                self._surface.forget(key)

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Composite the persistent canvas and live cursors onto the overlay."""
        if self._surface is None:
            return
        fade = 1.0
        if self._clearing:
            duration = max(self._number("clear_duration"), 1e-6)
            fade = max(0.0, 1.0 - self._clear_age / duration)
        self._surface.composite(overlay_rgba, fade)

        color = self._color("drawing_color")
        for key, point in self._cursor_points.items():
            intensity = 1.0 if key in self._drawing_hands else 0.55
            radial_glow(
                overlay_rgba,
                point,
                int(self._number("cursor_radius")),
                color,
                intensity,
                int(self._number("cursor_rings")),
            )

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Draw a deterministic glowing spiral for debugging and previews."""
        if self._surface is None:
            return
        cx, cy = origin
        prev = (cx, cy)
        for i in range(1, 35):
            theta = i * 0.4
            r = 10 + i * 4
            curr = (cx + r * math.cos(theta), cy + r * math.sin(theta))
            self._surface.segment(prev, curr)
            prev = curr
        self._stroke_count += 1

    def clear(self) -> None:
        """Begin a time-driven dissolve of the persistent canvas."""
        if self._surface is None or not np.any(self._surface.canvas[:, :, 3]):
            return
        self._clearing = True
        self._clear_age = 0.0
        self._last_points.clear()
        self._stroke_count = 0

    def status(self) -> dict[str, Any]:
        """Return compact drawing state for the HUD."""
        return {
            "drawing": bool(self._drawing_hands),
            "clearing": self._clearing,
            "strokes": self._stroke_count,
        }

    def _append_point(self, key: str, point: tuple[float, float]) -> None:
        if self._surface is None:
            return
        previous = self._last_points.get(key)
        self._last_points[key] = point
        if previous is None:
            return
        distance = math.dist(previous, point)
        if distance < self._number("minimum_point_distance"):
            return
        spacing = max(self._number("interpolation_distance"), 1.0)
        steps = min(
            max(1, math.ceil(distance / spacing)),
            max(1, int(self._number("max_interpolation_steps"))),
        )
        start = previous
        for index in range(1, steps + 1):
            amount = index / steps
            end = (
                previous[0] + (point[0] - previous[0]) * amount,
                previous[1] + (point[1] - previous[1]) * amount,
            )
            self._surface.segment(start, end)
            start = end
        self._stroke_count += 1

    def _spawn_sparks(self, point: tuple[float, float], dt: float) -> None:
        if self.ctx is None or self._surface is None:
            return
        self._spark_budget += dt * self._number("spark_rate")
        count = min(int(self._spark_budget), 4)
        self._spark_budget -= count
        self._surface.spawn_sparks(self.ctx.particles, point, count, self._stroke_count)

    def _on_gesture_started(self, event: Event) -> None:
        if not isinstance(event, GestureStartedEvent):
            return
        if event.gesture is DRAW_GESTURE:
            self._drawing_hands.add(event.handedness)
            self._hover_hands.discard(event.handedness)
        elif event.gesture is HOVER_GESTURE:
            self._hover_hands.add(event.handedness)
            self._drawing_hands.discard(event.handedness)
        elif event.gesture in CLEAR_GESTURES:
            self.clear()

    def _on_gesture_ended(self, event: Event) -> None:
        if not isinstance(event, GestureEndedEvent):
            return
        if event.gesture is DRAW_GESTURE:
            self._drawing_hands.discard(event.handedness)
            self._last_points.pop(event.handedness, None)
        elif event.gesture is HOVER_GESTURE:
            self._hover_hands.discard(event.handedness)

    def _number(self, name: str) -> float:
        value = self._cfg.get(name, 0.0)
        return float(value) if isinstance(value, int | float) else 0.0

    def _color(self, name: str) -> tuple[int, int, int]:
        return self._surface.color(name) if self._surface else (255, 255, 255)

    def _reset_interaction(self) -> None:
        self._drawing_hands.clear()
        self._hover_hands.clear()
        self._last_points.clear()
        self._cursor_points.clear()
        if self._surface:
            self._surface.reset()
        self._clear_age = 0.0
        self._clearing = False
        self._stroke_count = 0
        self._spark_budget = 0.0
