"""Pose-only Thunder Breathing state machine supporting variant selection and post-fx controls."""

from __future__ import annotations

import math
from enum import StrEnum
from typing import TYPE_CHECKING, Any

import numpy as np

from animevision.powers.base_power import BasePower
from animevision.powers.thunder_breathing.visuals import ThunderVisuals
from animevision.utils.geometry import landmark_to_pixel

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["ThunderBreathingPower", "ThunderState"]

_LEFT_SHOULDER = 11
_RIGHT_SHOULDER = 12
_LEFT_WRIST = 15
_RIGHT_WRIST = 16


class ThunderState(StrEnum):
    """Thunder Breathing animation states."""

    IDLE = "idle"
    CHARGING = "charging"
    STRIKING = "striking"
    RECOVER = "recover"


class ThunderBreathingPower(BasePower):
    """Charge from a raised wrist and release a full-frame lightning strike with 4 variants."""

    name = "thunder_breathing"
    display_name = "Thunder Breathing"
    version = "1.1.0"
    needs_hands = False
    needs_pose = True

    def __init__(self) -> None:
        """Create an inactive lightning power."""
        super().__init__()
        self.state = ThunderState.IDLE
        self._age = 0.0
        self._origin = (0, 0)
        self._direction = (1.0, -0.2)
        self._cfg: dict[str, Any] = {}
        self._visuals: ThunderVisuals | None = None
        self._particle_budget = 0.0

        # State machine variables
        self._selected_variant = "thunderclap"
        self._lost_tracking_time = 0.0
        self._cooldown_remaining = 0.0

    def setup(self, ctx: PowerContext) -> None:
        """Load plugin settings and allocate reusable lightning geometry."""
        super().setup(ctx)
        settings = self._config("", {})
        self._cfg = settings if isinstance(settings, dict) else {}
        self._visuals = ThunderVisuals(self._cfg)
        self._reset()

    def teardown(self) -> None:
        """Clear transient state and reset post fx settings when switching powers."""
        self._reset()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance the raised-wrist charge and lightning strike phases with tracking safety."""
        del hands
        step = max(0.0, dt)
        self._age += step

        # Cooldown timer
        if self._cooldown_remaining > 0.0:
            self._cooldown_remaining = max(0.0, self._cooldown_remaining - step)

        raised = self._raised_wrist(pose)

        # IDLE -> CHARGING
        if self.state is ThunderState.IDLE:
            if raised is not None and self._cooldown_remaining <= 0.0:
                self.state = ThunderState.CHARGING
                self._age = 0.0
                self._origin = raised
                self._lost_tracking_time = 0.0
                self._selected_variant = "thunderclap"
            return

        # CHARGING
        if self.state is ThunderState.CHARGING:
            if raised is None:
                # Wrist tracking lost hysteresis
                self._lost_tracking_time += step
                if self._lost_tracking_time > self._number("tracking_grace"):
                    if self._age >= self._number("minimum_charge"):
                        self._fire_strike(pose)
                    else:
                        self._reset()
                    return
            else:
                self._lost_tracking_time = 0.0
                self._origin = raised

            # Continuously update selected variant based on current duration
            self._selected_variant = self._get_selected_variant(self._age, pose)

            self._emit_particles(step)

            # Auto-fire at maximum charge limit
            if self._age >= self._number("charge_duration"):
                self._fire_strike(pose)
            return

        # STRIKING
        if self.state is ThunderState.STRIKING:
            self._emit_particles(step)
            if self._age >= self._number("strike_duration"):
                self.state = ThunderState.RECOVER
                self._age = 0.0
            return

        # RECOVER
        if self.state is ThunderState.RECOVER:
            if self._age >= self._number("recover_duration"):
                self._reset()

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render lightning exclusively to the shared RGBA overlay."""
        if self._visuals is None or self.ctx is None:
            return

        preset = self.ctx.post_fx.preset if self.ctx.post_fx else "balanced"

        if self.state is ThunderState.CHARGING:
            duration = max(self._number("charge_duration"), 1e-6)
            self._visuals.charge(overlay_rgba, self._origin, min(1.0, self._age / duration))
        elif self.state is ThunderState.STRIKING:
            self._visuals.strike(
                overlay_rgba,
                self._origin,
                self._direction,
                self._age,
                variant=self._selected_variant,
                preset=preset,
            )

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Release a strike immediately for deterministic previews."""
        length = math.hypot(*direction)
        if length <= 1e-6:
            return
        self._origin = (int(origin[0]), int(origin[1]))
        self._direction = (direction[0] / length, direction[1] / length)
        self.state = ThunderState.STRIKING
        self._age = 0.0
        self._selected_variant = "thunderclap"
        self._apply_post_fx()

    def status(self) -> dict[str, Any]:
        """Expose the active phase to the HUD."""
        return {
            "state": self.state.value,
            "variant": self._selected_variant if self.state in (ThunderState.CHARGING, ThunderState.STRIKING) else "none",
        }

    def cooldown_fraction(self) -> float:
        """Return phase progress for the HUD bar (1.0 = ready)."""
        if self.state is ThunderState.CHARGING:
            return min(1.0, self._age / max(self._number("charge_duration"), 1e-6))
        if self.state is ThunderState.RECOVER:
            return min(1.0, self._age / max(self._number("recover_duration"), 1e-6))
        if self._cooldown_remaining > 0.0:
            return 1.0 - (self._cooldown_remaining / max(self._number("recover_duration"), 1e-6))
        return 1.0

    def get_screen_offset(self) -> tuple[float, float]:
        """Return a sharp deterministic shake during the strike."""
        if self.state is not ThunderState.STRIKING:
            return 0.0, 0.0
        strength = self._number("screen_shake")
        return math.sin(self._age * 61.0) * strength, math.cos(self._age * 47.0) * strength

    def _get_selected_variant(self, duration: float, pose: PoseResult | None) -> str:
        if duration < self._number("sixfold_charge"):
            return "thunderclap"
        elif duration < self._number("advanced_charge"):
            return "sixfold"
        else:
            if self._both_wrists_raised(pose):
                return "eightfold"
            elif self._is_leaning_forward(pose):
                return "godspeed"
            return "sixfold"

    def _is_leaning_forward(self, pose: PoseResult | None) -> bool:
        if pose is None or not pose.detected or len(pose.landmarks) <= 12:
            return False
        nose = pose.landmarks[0]
        left_shoulder = pose.landmarks[_LEFT_SHOULDER]
        right_shoulder = pose.landmarks[_RIGHT_SHOULDER]

        shoulder_y = (left_shoulder.y + right_shoulder.y) * 0.5
        shoulder_span = max(1e-6, abs(left_shoulder.x - right_shoulder.x))

        head_dist = abs(nose.y - shoulder_y)
        return (head_dist / shoulder_span) < self._number("lean_ratio")

    def _both_wrists_raised(self, pose: PoseResult | None) -> bool:
        if pose is None or not pose.detected or len(pose.landmarks) <= _RIGHT_WRIST:
            return False
        left_wrist = pose.landmarks[_LEFT_WRIST]
        right_wrist = pose.landmarks[_RIGHT_WRIST]
        left_shoulder = pose.landmarks[_LEFT_SHOULDER]
        right_shoulder = pose.landmarks[_RIGHT_SHOULDER]

        threshold = self._number("trigger_wrist_raise")
        return (left_wrist.y < left_shoulder.y - threshold) and (right_wrist.y < right_shoulder.y - threshold)

    def _fire_strike(self, pose: PoseResult | None) -> None:
        duration = self._age
        self.state = ThunderState.STRIKING
        self._age = 0.0
        self._selected_variant = self._get_selected_variant(duration, pose)
        self._cooldown_remaining = self._number("recover_duration")

        self._apply_post_fx()

        # Play audio cue
        if self.ctx and self.ctx.audio:
            self.ctx.audio.play("thunder_strike")

    def _apply_post_fx(self) -> None:
        """Apply the selected form's screen effects for live and preview strikes."""
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            preset = p_fx.preset
            flash_scale = self._number("performance_flash_scale") if preset == "performance" else 1.0

            if self._selected_variant == "thunderclap":
                p_fx.trigger_shake(amplitude=12.0, frequency=30.0, decay=5.0)
                p_fx.trigger_flash(
                    color=(255, 255, 255),
                    alpha=0.8 * flash_scale,
                    decay=4.0,
                )
                p_fx.trigger_zoom(target=1.05, speed=5.0, decay=3.0)
            elif self._selected_variant == "sixfold":
                p_fx.trigger_shake(amplitude=16.0, frequency=35.0, decay=5.5)
                p_fx.trigger_flash(color=(255, 220, 0), alpha=0.85 * flash_scale, decay=4.5)
                p_fx.trigger_zoom(target=1.08, speed=6.0, decay=3.5)
                p_fx.trigger_shockwave(center=self._origin, max_radius=300.0, speed=700.0)
            elif self._selected_variant == "eightfold":
                p_fx.trigger_shake(amplitude=20.0, frequency=38.0, decay=6.0)
                p_fx.trigger_flash(color=(255, 200, 0), alpha=0.9 * flash_scale, decay=5.0)
                p_fx.trigger_zoom(target=1.12, speed=8.0, decay=4.0)
                p_fx.trigger_shockwave(center=self._origin, max_radius=400.0, speed=850.0)
            elif self._selected_variant == "godspeed":
                p_fx.trigger_shake(amplitude=28.0, frequency=45.0, decay=7.0)
                p_fx.trigger_flash(color=(255, 255, 255), alpha=0.95 * flash_scale, decay=6.0)
                p_fx.trigger_zoom(target=1.20, speed=10.0, decay=5.0)
                p_fx.trigger_shockwave(center=self._origin, max_radius=500.0, speed=1000.0)

                # Apply heavy trails and chromatic shift for Godspeed (if not performance)
                if preset != "performance":
                    p_fx.chromatic_offset = 12
                    p_fx.set_trails(length=6, decay=0.8)

    def _raised_wrist(self, pose: PoseResult | None) -> tuple[int, int] | None:
        if self.ctx is None or pose is None or not pose.detected:
            return None
        if len(pose.landmarks) <= _RIGHT_WRIST:
            return None
        threshold = self._number("trigger_wrist_raise")
        for wrist_index, shoulder_index in (
            (_LEFT_WRIST, _LEFT_SHOULDER),
            (_RIGHT_WRIST, _RIGHT_SHOULDER),
        ):
            wrist = pose.landmarks[wrist_index]
            shoulder = pose.landmarks[shoulder_index]
            if wrist.y < shoulder.y - threshold:
                return landmark_to_pixel(wrist, *self.ctx.frame_size)
        return None

    def _emit_particles(self, dt: float) -> None:
        if self.ctx is None:
            return
        self._particle_budget += max(0.0, dt) * self._number("particle_rate")
        count = min(int(self._particle_budget), 6)
        self._particle_budget -= count
        color = self._visuals.color("lightning_color") if self._visuals else (255, 255, 255)
        for index in range(count):
            angle = self._age * 19.0 + index * 2.399
            speed = self._number("particle_speed")
            self.ctx.particles.spawn(
                self._origin[0],
                self._origin[1],
                math.cos(angle) * speed,
                math.sin(angle) * speed,
                self._number("particle_lifetime"),
                color,
                self._number("particle_size"),
                fade=True,
            )

    def _number(self, name: str) -> float:
        value = self._cfg.get(name, 0.0)
        return float(value) if isinstance(value, int | float) else 0.0

    def _reset(self) -> None:
        self.state = ThunderState.IDLE
        self._age = 0.0
        self._particle_budget = 0.0
        self._lost_tracking_time = 0.0
        self._selected_variant = "thunderclap"

        # Clear any sustained post-processing values
        if self.ctx and self.ctx.post_fx:
            self.ctx.post_fx.chromatic_offset = 0
            self.ctx.post_fx.set_trails(length=0)
