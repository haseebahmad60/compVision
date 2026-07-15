"""Cinematic pose-driven Ninth Form flame strike power plugin."""

from __future__ import annotations

import random
from enum import StrEnum
from typing import TYPE_CHECKING, Any

import cv2
import numpy as np

from animevision.powers.base_power import BasePower
from animevision.utils.geometry import distance, landmark_to_pixel
from animevision.vision.base_tracker import Landmark

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["NinthFormPower", "NinthFormState"]

_LEFT_SHOULDER = 11
_RIGHT_SHOULDER = 12
_LEFT_WRIST = 15
_RIGHT_WRIST = 16


class NinthFormState(StrEnum):
    """Ninth Form power states."""

    IDLE = "idle"
    CHARGING = "charging"
    STRIKING = "striking"
    RECOVER = "recover"


class NinthFormPower(BasePower):
    """High-charge flame strike triggered by holding wrists near shoulders."""

    name = "ninth_form"
    display_name = "Ninth Form"
    version = "1.0.0"
    needs_hands = False
    needs_pose = True

    def __init__(self) -> None:
        """Initialize the Ninth Form power with preallocated point buffers."""
        super().__init__()
        self.state = NinthFormState.IDLE
        self._age = 0.0
        self._charge_timer = 0.0
        self._lost_tracking = 0.0
        self._particle_budget = 0.0
        self._cooldown_remaining = 0.0
        self._origin = (0, 0)
        self._cfg: dict[str, Any] = {}

        # Zero-Allocation point buffer
        self._max_segments = 64
        self._point_buffer = np.zeros((self._max_segments + 1, 1, 2), dtype=np.int32)

    def setup(self, ctx: PowerContext) -> None:
        """Set up the power context and configurations."""
        super().setup(ctx)
        settings = self._config("", {})
        self._cfg = settings if isinstance(settings, dict) else {}
        self._reset()

    def teardown(self) -> None:
        """Teardown the power and reset post-processing effects."""
        self._reset()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance timers and run the pose state machine with tracking drop protection."""
        del hands
        step = max(0.0, dt)
        self._age += step

        # Cooldown timer decrement
        if self._cooldown_remaining > 0.0:
            self._cooldown_remaining = max(0.0, self._cooldown_remaining - step)

        # Check wrists near shoulders condition
        cond_met = False
        if pose is not None and pose.detected and len(pose.landmarks) > max(_LEFT_WRIST, _RIGHT_WRIST):
            lw = pose.landmarks[_LEFT_WRIST]
            rw = pose.landmarks[_RIGHT_WRIST]
            ls = pose.landmarks[_LEFT_SHOULDER]
            rs = pose.landmarks[_RIGHT_SHOULDER]
            d_left = distance(lw, ls)
            d_right = distance(rw, rs)
            if d_left < 0.12 and d_right < 0.12:
                cond_met = True

        # State transitions
        if self.state is NinthFormState.IDLE:
            if cond_met and self._cooldown_remaining <= 0.0:
                self.state = NinthFormState.CHARGING
                self._charge_timer = step
                self._age = 0.0
                self._lost_tracking = 0.0
            return

        if self.state is NinthFormState.CHARGING:
            if cond_met:
                self._charge_timer += step
                self._lost_tracking = 0.0
                self._emit_charging_particles(pose, step)
            else:
                # Use hysteresis for tracking drops
                if pose is None or not pose.detected:
                    self._lost_tracking += step
                    if self._lost_tracking > 0.15:
                        if self._charge_timer > 1.5:
                            self._trigger_strike(pose)
                        else:
                            self._reset()
                else:
                    # Explicit release gesture (wrists moved away from shoulders)
                    if self._charge_timer > 1.5:
                        self._trigger_strike(pose)
                    else:
                        self._reset()
            return

        if self.state is NinthFormState.STRIKING:
            self._emit_striking_particles(step)
            strike_dur = self._number("strike_duration")
            if strike_dur <= 0.0:
                strike_dur = 0.8
            if self._age >= strike_dur:
                self.state = NinthFormState.RECOVER
                self._age = 0.0
                # Clean up sustained post-fx parameters
                self._cleanup_post_fx()
            return

        if self.state is NinthFormState.RECOVER:
            recover_dur = self._number("recover_duration")
            if recover_dur <= 0.0:
                recover_dur = 2.0
            if self._age >= recover_dur:
                self.state = NinthFormState.IDLE
                self._age = 0.0
                self._charge_timer = 0.0

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render the cinematic flame slash to the visual effects overlay."""
        if self.state is not NinthFormState.STRIKING or self.ctx is None:
            return

        preset = self.ctx.post_fx.preset if self.ctx.post_fx else "balanced"
        if preset == "performance":
            segments = 16
        elif preset == "balanced":
            segments = 32
        else:
            segments = 64

        W, H = self.ctx.frame_size
        p0 = (int(self._origin[0] - W * 0.35), int(self._origin[1] - H * 0.25))
        p2 = (int(self._origin[0] + W * 0.35), int(self._origin[1] + H * 0.25))
        p1 = (int(self._origin[0] + W * 0.1), int(self._origin[1] - H * 0.35))

        t = min(1.0, self._age / max(self._number("strike_duration"), 1e-6))
        t_start = max(0.0, t * 1.5 - 0.5)
        t_end = min(1.0, t * 1.5)

        # Update preallocated buffer in-place
        for i in range(segments + 1):
            s = i / segments
            u = t_start + s * (t_end - t_start)
            omu = 1.0 - u
            x = omu * omu * p0[0] + 2.0 * omu * u * p1[0] + u * u * p2[0]
            y = omu * omu * p0[1] + 2.0 * omu * u * p1[1] + u * u * p2[1]
            self._point_buffer[i, 0, 0] = int(x)
            self._point_buffer[i, 0, 1] = int(y)

        curve = (self._point_buffer[:segments + 1],)
        opacity = int(255 * (1.0 - t))
        if opacity <= 0:
            return

        thick = int(self._number("slash_thickness"))
        if thick <= 0:
            thick = 8

        # Draw red/orange/white flame slash
        if preset != "performance":
            cv2.polylines(overlay_rgba, curve, False, (0, 0, 255, int(opacity * 0.4)), thick * 3, cv2.LINE_AA)

        cv2.polylines(overlay_rgba, curve, False, (0, 100, 255, int(opacity * 0.8)), int(thick * 1.5), cv2.LINE_AA)
        cv2.polylines(overlay_rgba, curve, False, (255, 255, 255, opacity), max(1, thick // 2), cv2.LINE_AA)

    def status(self) -> dict[str, Any]:
        """Expose current state for the HUD."""
        return {"state": self.state.value, "charge": self._charge_timer}

    def cooldown_fraction(self) -> float:
        """Return cooldown/charge status fraction."""
        if self.state is NinthFormState.CHARGING:
            return min(1.0, self._charge_timer / 1.5)
        if self.state is NinthFormState.RECOVER:
            return min(1.0, self._age / max(self._number("recover_duration"), 1e-6))
        if self._cooldown_remaining > 0.0:
            return 1.0 - (self._cooldown_remaining / max(self._number("cooldown_duration"), 1e-6))
        return 1.0

    def _trigger_strike(self, pose: PoseResult | None) -> None:
        self.state = NinthFormState.STRIKING
        self._age = 0.0

        cooldown_dur = self._number("cooldown_duration")
        if cooldown_dur <= 0.0:
            cooldown_dur = 2.0
        self._cooldown_remaining = cooldown_dur

        if pose is not None and pose.detected and len(pose.landmarks) > max(_LEFT_SHOULDER, _RIGHT_SHOULDER):
            ls = pose.landmarks[_LEFT_SHOULDER]
            rs = pose.landmarks[_RIGHT_SHOULDER]
            self._origin = landmark_to_pixel(
                Landmark(x=(ls.x + rs.x) * 0.5, y=(ls.y + rs.y) * 0.5, z=0.0),
                *self.ctx.frame_size
            )
        else:
            W, H = self.ctx.frame_size
            self._origin = (W // 2, H // 2)

        # Trigger post fx recoil
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            preset = p_fx.preset

            p_fx.trigger_zoom(target=1.20)
            p_fx.trigger_shake(amplitude=25.0)

            if preset != "performance":
                p_fx.set_color_grading(contrast=1.5, saturation=0.2)
                p_fx.chromatic_offset = 15

    def _emit_charging_particles(self, pose: PoseResult | None, dt: float) -> None:
        if self.ctx is None or pose is None or not pose.detected:
            return
        preset = self.ctx.post_fx.preset if self.ctx.post_fx else "balanced"
        max_spawn = 4 if preset == "performance" else (12 if preset == "balanced" else 24)

        self._particle_budget += dt * self._number("particle_rate")
        count = min(int(self._particle_budget), max_spawn)
        self._particle_budget -= count

        for _ in range(count):
            hand_idx = _LEFT_WRIST if random.random() < 0.5 else _RIGHT_WRIST
            if len(pose.landmarks) > hand_idx:
                lm = pose.landmarks[hand_idx]
                px, py = landmark_to_pixel(lm, *self.ctx.frame_size)
                px += random.uniform(-15.0, 15.0)
                py += random.uniform(-15.0, 15.0)

                vx = random.uniform(-30.0, 30.0)
                vy = random.uniform(-60.0, -20.0)

                color = (0, 0, 255) if random.random() < 0.6 else (255, 255, 255)
                self.ctx.particles.spawn(
                    x=px,
                    y=py,
                    vx=vx,
                    vy=vy,
                    life=self._number("particle_lifetime"),
                    color=color,
                    size=self._number("particle_size"),
                    fade=True,
                )

    def _emit_striking_particles(self, dt: float) -> None:
        if self.ctx is None:
            return
        preset = self.ctx.post_fx.preset if self.ctx.post_fx else "balanced"
        max_spawn = 4 if preset == "performance" else (12 if preset == "balanced" else 24)

        self._particle_budget += dt * self._number("particle_rate")
        count = min(int(self._particle_budget), max_spawn)
        self._particle_budget -= count

        W, H = self.ctx.frame_size
        p0 = (int(self._origin[0] - W * 0.35), int(self._origin[1] - H * 0.25))
        p2 = (int(self._origin[0] + W * 0.35), int(self._origin[1] + H * 0.25))
        p1 = (int(self._origin[0] + W * 0.1), int(self._origin[1] - H * 0.35))

        t = min(1.0, self._age / max(self._number("strike_duration"), 1e-6))
        t_start = max(0.0, t * 1.5 - 0.5)
        t_end = min(1.0, t * 1.5)

        for _ in range(count):
            u = random.uniform(t_start, t_end)
            omu = 1.0 - u
            px = omu * omu * p0[0] + 2.0 * omu * u * p1[0] + u * u * p2[0]
            py = omu * omu * p0[1] + 2.0 * omu * u * p1[1] + u * u * p2[1]

            vx = random.uniform(-40.0, 40.0)
            vy = random.uniform(-40.0, 40.0) - 20.0

            color = (0, 0, 255) if random.random() < 0.6 else (255, 255, 255)
            self.ctx.particles.spawn(
                x=px,
                y=py,
                vx=vx,
                vy=vy,
                life=self._number("particle_lifetime"),
                color=color,
                size=self._number("particle_size"),
                fade=True,
            )

    def _number(self, name: str) -> float:
        value = self._cfg.get(name, 0.0)
        return float(value) if isinstance(value, int | float) else 0.0

    def _reset(self) -> None:
        self.state = NinthFormState.IDLE
        self._age = 0.0
        self._charge_timer = 0.0
        self._lost_tracking = 0.0
        self._particle_budget = 0.0
        self._cooldown_remaining = 0.0
        self._cleanup_post_fx()

    def _cleanup_post_fx(self) -> None:
        if self.ctx and self.ctx.post_fx:
            self.ctx.post_fx.chromatic_offset = 0
            self.ctx.post_fx.set_color_grading(contrast=1.0, saturation=1.0, brightness=0.0)

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Force a strike immediately for debugging, benchmarks, and previews."""
        del direction
        self.state = NinthFormState.STRIKING
        self._age = 0.0
        self._origin = origin

        # Trigger post fx recoil if context exists
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            preset = p_fx.preset
            p_fx.trigger_zoom(target=1.20)
            p_fx.trigger_shake(amplitude=25.0)
            if preset != "performance":
                p_fx.set_color_grading(contrast=1.5, saturation=0.2)
                p_fx.chromatic_offset = 15
