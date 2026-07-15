"""Persistent air drawing with rune recognition and interactive air-palette controls."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import cv2
import numpy as np

from animevision.core.events import GestureEndedEvent, GestureStartedEvent
from animevision.gesture.gesture_types import GestureType
from animevision.powers.base_power import BasePower
from animevision.powers.magic_drawing.canvas import MagicDrawingSurface
from animevision.powers.magic_drawing.gestures import (
    CLEAR_GESTURES,
    DRAW_GESTURE,
    HOVER_GESTURE,
)
from animevision.powers.magic_drawing.recognition import RuneRecognizer, centroid
from animevision.renderer.effects import (
    BarrierEffect,
    ExplosionEffect,
    FlameEffect,
    MagicBeamEffect,
    PortalEffect,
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
    """Air-drawing power with shape-recognition rune casting and interactive HUD palette."""

    name = "magic_drawing"
    display_name = "Magic Drawing"
    version = "1.1.0"
    min_api = 1
    needs_hands = True
    needs_pose = False

    def __init__(self) -> None:
        """Create drawing state."""
        super().__init__()
        self._surface: MagicDrawingSurface | None = None
        self._cfg: dict[str, Any] = {}
        self._drawing_hands: set[str] = set()
        self._hover_hands: set[str] = set()

        # Stroke coordinates cache for recognition
        self._stroke_points: list[tuple[float, float]] = []

        self._last_points: dict[str, tuple[float, float]] = {}
        self._cursor_points: dict[str, tuple[int, int]] = {}
        self._clear_age = 0.0
        self._clearing = False
        self._stroke_count = 0
        self._spark_budget = 0.0

        # Rune recognition
        self._recognizer = RuneRecognizer()
        self._cast_cooldown = 0.0
        self._last_cast_rune = ""
        self._last_cast_time = 0.0

    @property
    def canvas(self) -> np.ndarray | None:
        """Expose the private canvas read-only for diagnostics."""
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
            "pulse_speed",
            "max_stroke_points",
            "max_strokes",
            "palette_colors",
            "rune_min_stroke_length",
            "rune_closure_ratio",
            "rune_min_confidence",
            "rune_margin_threshold",
            "cast_cooldown",
            "cast_announcement_duration",
            "debug_rune_radius",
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
        """Smooth fingertips, interpolate strokes, run palette selection, and update timers."""
        del pose
        step = max(0.0, dt)

        # Update cast cooldown & pulse animations
        if self._cast_cooldown > 0.0:
            self._cast_cooldown = max(0.0, self._cast_cooldown - step)
        if self._last_cast_time > 0.0:
            self._last_cast_time = max(0.0, self._last_cast_time - step)
            if self._last_cast_time <= 0.0:
                self._last_cast_rune = ""

        if self._surface is not None:
            self._surface.update_pulses(step)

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

            # Minority Report style Air-Palette:
            # If the index finger tip is in the top 10% of the screen, select a color
            # relative to the horizontal position.
            if point[1] < 0.1 * height:
                x_pct = point[0] / width
                palette_size = len(self._surface.palette)
                color_idx = min(palette_size - 1, max(0, int(x_pct * palette_size)))
                self._surface.color_index = color_idx
                # Do not draw while selecting color
                self._last_points.pop(key, None)
                continue

            # Draw / Erase segment accumulation
            if key in self._drawing_hands:
                # Accumulate points for active stroke recognition (if pointing)
                if not self._surface.eraser_mode:
                    self._stroke_points.append(point)
                self._append_point(key, point, step)

        for key in set(self._cursor_points) - visible:
            self._cursor_points.pop(key, None)
            self._last_points.pop(key, None)
            if self._surface:
                self._surface.forget(key)

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Composite drawings, cursors, and the air-palette UI onto the overlay."""
        if self._surface is None or self.ctx is None:
            return
        fade = 1.0
        if self._clearing:
            duration = max(self._number("clear_duration"), 1e-6)
            fade = max(0.0, 1.0 - self._clear_age / duration)
        self._surface.composite(overlay_rgba, fade)

        # 1. Draw Cursors
        color = self._color("drawing_color")
        for key, point in self._cursor_points.items():
            if self._surface.eraser_mode:
                # Draw white target cursor for eraser
                cv2.circle(overlay_rgba, point, int(self._number("cursor_radius") * 1.5), (255, 255, 255, 180), 2, cv2.LINE_AA)
            else:
                intensity = 1.0 if key in self._drawing_hands else 0.55
                radial_glow(
                    overlay_rgba,
                    point,
                    int(self._number("cursor_radius")),
                    color,
                    intensity,
                    int(self._number("cursor_rings")),
                )

        # 2. Draw Air-Palette HUD Bar at the top (top 10% region)
        width, height = self.ctx.frame_size
        bar_height = int(height * 0.08)
        # Draw translucent background bar
        cv2.rectangle(overlay_rgba, (0, 0), (width, bar_height), (20, 20, 20, 150), -1)

        # Draw color nodes
        node_width = width // len(self._surface.palette)
        for i, col in enumerate(self._surface.palette):
            cx = i * node_width + node_width // 2
            cy = bar_height // 2
            is_active = (self._surface.color_index == i) and not self._surface.eraser_mode
            radius = 16 if is_active else 10

            # Glow for active node
            if is_active:
                cv2.circle(overlay_rgba, (cx, cy), radius + 8, (*col, 100), -1, cv2.LINE_AA)
            cv2.circle(overlay_rgba, (cx, cy), radius, (*col, 220), -1, cv2.LINE_AA)
            cv2.circle(overlay_rgba, (cx, cy), radius - 3, (255, 255, 255, 255), 1, cv2.LINE_AA)

        # Draw Eraser Indicator in HUD if active
        if self._surface.eraser_mode:
            cv2.putText(
                overlay_rgba,
                "ERASER MODE ACTIVE",
                (24, bar_height + 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255, 220),
                2,
                cv2.LINE_AA,
            )

        # Draw Rune Announcement text
        if self._last_cast_rune:
            cv2.putText(
                overlay_rgba,
                f"CAST RUNE: {self._last_cast_rune.upper()}!",
                (width // 2 - 140, height // 2 - 180),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (
                    255,
                    255,
                    255,
                    int(255 * self._last_cast_time / self._number("cast_announcement_duration")),
                ),
                3,
                cv2.LINE_AA,
            )

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Draw a deterministic layered rune and cast a portal for previews."""
        if self._surface is None or self.ctx is None:
            return
        cx, cy = origin
        radius = self._number("debug_rune_radius")
        thickness = self._number("drawing_thickness")
        for scale, segments in ((1.0, 48), (0.58, 32)):
            points = [
                (
                    cx + radius * scale * math.cos(index * math.tau / segments),
                    cy + radius * scale * math.sin(index * math.tau / segments),
                )
                for index in range(segments)
            ]
            for index, point in enumerate(points):
                self._surface.draw_segment(
                    points[index - 1],
                    point,
                    self._surface.current_color,
                    thickness,
                )
        star = []
        for index in range(10):
            angle = -math.pi / 2.0 + index * math.pi / 5.0
            point_radius = radius * (0.48 if index % 2 == 0 else 0.2)
            star.append((cx + math.cos(angle) * point_radius, cy + math.sin(angle) * point_radius))
        for index, point in enumerate(star):
            self._surface.draw_segment(
                star[index - 1],
                point,
                self._surface.current_color,
                thickness,
            )
        self._stroke_count += 1

        portal = PortalEffect(cx, cy, self.ctx.particles, self.ctx.config.config.effects.portal)
        self.ctx.effects.spawn(portal)

    def clear(self) -> None:
        """Begin a time-driven dissolve of the persistent canvas."""
        if self._surface is None or not np.any(self._surface.canvas[:, :, 3]):
            return
        self._clearing = True
        self._clear_age = 0.0
        self._last_points.clear()
        self._stroke_count = 0
        self._stroke_points.clear()

    def status(self) -> dict[str, Any]:
        """Return compact drawing state for the HUD."""
        return {
            "drawing": bool(self._drawing_hands),
            "clearing": self._clearing,
            "strokes": self._stroke_count,
            "mode": "ERASER" if (self._surface and self._surface.eraser_mode) else "PAINT",
        }

    def _append_point(self, key: str, point: tuple[float, float], dt: float) -> None:
        if self._surface is None or self.ctx is None:
            return

        self._surface.append_stroke_point(point, dt, self.ctx.particles, self._stroke_count)
        self._last_points[key] = point

    def _on_gesture_started(self, event: Event) -> None:
        if not isinstance(event, GestureStartedEvent):
            return
        if event.gesture is DRAW_GESTURE:
            self._drawing_hands.add(event.handedness)
            self._hover_hands.discard(event.handedness)
            if self._surface:
                self._surface.eraser_mode = False
                self._surface.start_stroke()
            self._stroke_points.clear()
        elif event.gesture is HOVER_GESTURE:
            # Peace sign triggers Eraser Mode drawing!
            self._drawing_hands.add(event.handedness)
            self._hover_hands.discard(event.handedness)
            if self._surface:
                self._surface.eraser_mode = True
                self._surface.start_stroke()
        elif event.gesture == GestureType.THUMBS_UP:
            # Thumbs Up gesture triggers UNDO
            if self._surface:
                self._surface.undo()
                if self.ctx and self.ctx.post_fx:
                    self.ctx.post_fx.trigger_shake(amplitude=5.0, frequency=20.0, decay=4.0)
        elif event.gesture in CLEAR_GESTURES:
            self.clear()

    def _on_gesture_ended(self, event: Event) -> None:
        if not isinstance(event, GestureEndedEvent):
            return
        if event.gesture is DRAW_GESTURE or event.gesture is HOVER_GESTURE:
            self._drawing_hands.discard(event.handedness)
            self._last_points.pop(event.handedness, None)

            if self._surface:
                completed_pts = self._surface.end_stroke()
                self._stroke_count += 1

                # Trigger rune recognition on stroke completion
                if completed_pts and not self._surface.eraser_mode:
                    self._attempt_rune_cast(completed_pts)

    def _attempt_rune_cast(self, stroke_pts: list[tuple[float, float]]) -> None:
        if self.ctx is None or self._cast_cooldown > 0.0:
            return

        rune = self._recognizer.recognize(
            stroke_pts,
            min_stroke_length=self._number("rune_min_stroke_length"),
            closure_ratio_threshold=self._number("rune_closure_ratio"),
            min_confidence=self._number("rune_min_confidence"),
            margin_threshold=self._number("rune_margin_threshold"),
        )

        if rune is not None:
            cx, cy = centroid(stroke_pts)
            self._cast_cooldown = self._number("cast_cooldown")
            self._last_cast_rune = rune
            self._last_cast_time = self._number("cast_announcement_duration")

            # Trigger standard cinematic recoil effects
            if self.ctx.post_fx:
                self.ctx.post_fx.trigger_flash(color=(255, 255, 255), alpha=0.75, decay=4.0)
                self.ctx.post_fx.trigger_shake(amplitude=12.0, frequency=38.0, decay=5.0)

            # Spawn the corresponding visual effect
            if rune == "circle":
                # Portal
                portal = PortalEffect(cx, cy, self.ctx.particles, self.ctx.config.config.effects.portal)
                self.ctx.effects.spawn(portal)
                self._play_cast_sound()
            elif rune == "star":
                # Explosion
                expl = ExplosionEffect(cx, cy, self.ctx.particles, lifetime=0.8, color=self._surface.current_color)
                self.ctx.effects.spawn(expl)
                self._play_cast_sound()
            elif rune == "triangle":
                # Flame
                flame = FlameEffect(cx, cy, self.ctx.particles, lifetime=1.5, color=self._surface.current_color)
                self.ctx.effects.spawn(flame)
                self._play_cast_sound()
            elif rune == "square":
                # Barrier
                barrier = BarrierEffect(cx, cy, self.ctx.particles, lifetime=2.0, color=self._surface.current_color)
                self.ctx.effects.spawn(barrier)
                self._play_cast_sound()
            elif rune == "infinity":
                # Magic Beam (direction is outwards/right)
                beam = MagicBeamEffect(
                    cx,
                    cy,
                    self.ctx.particles,
                    lifetime=1.2,
                    color=self._surface.current_color,
                    direction=(1.0, -0.1)
                )
                self.ctx.effects.spawn(beam)
                self._play_cast_sound()

    def _play_cast_sound(self) -> None:
        if self.ctx and self.ctx.audio:
            # Reuses standard web or Kamehameha trigger sounds for a premium click/whoosh
            self.ctx.audio.play("web_fire")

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
        self._stroke_points.clear()
        if self._surface:
            self._surface.reset()
        self._clear_age = 0.0
        self._clearing = False
        self._stroke_count = 0
        self._spark_budget = 0.0
        self._cast_cooldown = 0.0
        self._last_cast_rune = ""
        self._last_cast_time = 0.0
