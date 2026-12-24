"""Pose-driven Water Wheel power plugin."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Any

import numpy as np

from animevision.powers.base_power import BasePower
from animevision.powers.water_wheel.gestures import classify_water_wheel
from animevision.powers.water_wheel.visuals import WaterWheelVisuals
from animevision.utils.geometry import landmark_to_pixel

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["WaterState", "WaterWheelPower"]

_LEFT_SHOULDER = 11
_RIGHT_SHOULDER = 12
_LEFT_HIP = 23
_RIGHT_HIP = 24


class WaterState(StrEnum):
    """Water Wheel animation states."""

    IDLE = "idle"
    CHARGING = "charging"
    STRIKING = "striking"
    RECOVER = "recover"


class WaterWheelPower(BasePower):
    """Charge a water bubble and release a torso-spinning water wheel."""

    name = "water_wheel"
    display_name = "Water Wheel"
    version = "1.0.0"
    needs_hands = False
    needs_pose = True

    def __init__(self) -> None:
        """Create an inactive water wheel power."""
        super().__init__()
        self.state = WaterState.IDLE
        self._age = 0.0
        self._center = (0.0, 0.0)
        self._radius_x = 100.0
        self._radius_y = 50.0
        self._cfg: dict[str, Any] = {}
        self._visuals: WaterWheelVisuals | None = None
        self._selected_claim = None
        self._cooldown_remaining = 0.0

    def setup(self, ctx: PowerContext) -> None:
        """Load power settings and allocate drawing templates."""
        super().setup(ctx)
        self._cfg = self._config("", {})
        if not isinstance(self._cfg, dict):
            self._cfg = {}
        self._visuals = WaterWheelVisuals(self._cfg)
        self._reset()

    def teardown(self) -> None:
        """Clear active templates and reset post-fx color filters."""
        self._reset()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance the charging/striking state machine and calculate body shapes."""
        del hands
        step = max(0.0, dt)
        self._age += step

        # Decrement cooldown
        if self._cooldown_remaining > 0.0:
            self._cooldown_remaining = max(0.0, self._cooldown_remaining - step)

        # Classify current pose
        claim = classify_water_wheel(pose, self._cfg)

        # IDLE -> CHARGING
        if self.state is WaterState.IDLE:
            if claim is not None and self._cooldown_remaining <= 0.0:
                # Update visual centers based on torso hips
                self._update_torso_geometry(pose)
                self.state = WaterState.CHARGING
                self._age = 0.0
                self._selected_claim = claim
            return

        # CHARGING
        if self.state is WaterState.CHARGING:
            if claim is None:
                self._reset()
                return

            self._selected_claim = claim
            self._update_torso_geometry(pose)

            # Check if charged enough (charge duration is e.g. 0.8 seconds)
            charge_duration = 0.80
            if self._age >= charge_duration:
                self._fire_strike()
            return

        # STRIKING
        if self.state is WaterState.STRIKING:
            self._update_torso_geometry(pose)
            strike_dur = float(self._cfg.get("strike_duration", 0.75))
            if self._age >= strike_dur:
                self.state = WaterState.RECOVER
                self._age = 0.0
            return

        # RECOVER
        if self.state is WaterState.RECOVER:
            recover_dur = float(self._cfg.get("recover_duration", 0.50))
            if self._age >= recover_dur:
                self._reset()

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render water overlay visuals directly to the canvas."""
        if self._visuals is None or self.ctx is None:
            return

        if self.state is WaterState.CHARGING:
            charge_duration = 0.80
            # Draw a water bubble between user hands
            self._visuals.draw_charge(overlay_rgba, (int(self._center[0]), int(self._center[1])), min(1.0, self._age / charge_duration))
        elif self.state is WaterState.STRIKING:
            # Draw the rotating water wheel ribbon
            self._visuals.draw_ribbon(
                overlay_rgba,
                self._center,
                self._radius_x,
                self._radius_y,
                self._age,
                self.ctx.particles,
            )

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Release a water wheel strike immediately for previews and benchmarks."""
        del direction
        self._center = origin
        self._radius_x = 240.0
        self._radius_y = 100.0
        self.state = WaterState.STRIKING
        self._age = 0.0

    def status(self) -> dict[str, Any]:
        """Expose current state to the HUD."""
        return {
            "state": self.state.value,
            "confidence": self._selected_claim.confidence if self._selected_claim else 0.0,
        }

    def cooldown_fraction(self) -> float:
        """Return cooldown progress for the HUD bar."""
        if self.state is WaterState.CHARGING:
            return min(1.0, self._age / 0.80)
        if self.state is WaterState.RECOVER:
            recover_dur = max(0.01, float(self._cfg.get("recover_duration", 0.50)))
            return min(1.0, self._age / recover_dur)
        if self._cooldown_remaining > 0.0:
            total_cooldown = float(self._cfg.get("cooldown_duration", 1.5))
            return 1.0 - (self._cooldown_remaining / max(0.01, total_cooldown))
        return 1.0

    def _fire_strike(self) -> None:
        self.state = WaterState.STRIKING
        self._age = 0.0
        self._cooldown_remaining = float(self._cfg.get("cooldown_duration", 1.5))

        # Trigger screen-wide visual feedback via PostFxController
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            ampl = float(self._cfg.get("recoil_amplitude", 12.0))
            freq = float(self._cfg.get("recoil_frequency", 32.0))
            decay = float(self._cfg.get("recoil_decay", 4.8))
            zoom = float(self._cfg.get("recoil_zoom", 1.08))
            flash_decay = float(self._cfg.get("recoil_flash_decay", 4.0))

            p_fx.trigger_shake(amplitude=ampl, frequency=freq, decay=decay)
            p_fx.trigger_flash(color=(255, 200, 100), alpha=0.8, decay=flash_decay)  # Cyan-ish white flash
            p_fx.trigger_zoom(target=zoom, speed=6.0, decay=decay)
            p_fx.trigger_shockwave(center=(int(self._center[0]), int(self._center[1])), max_radius=360.0, speed=800.0)

        # Play strike sound
        if self.ctx and self.ctx.audio:
            self.ctx.audio.play("web_fire")

    def _update_torso_geometry(self, pose: PoseResult | None) -> None:
        if self.ctx is None or pose is None or not pose.detected or len(pose.landmarks) <= _RIGHT_HIP:
            return

        frame_w, frame_h = self.ctx.frame_size
        lh = pose.landmarks[_LEFT_HIP]
        rh = pose.landmarks[_RIGHT_HIP]
        ls = pose.landmarks[_LEFT_SHOULDER]
        rs = pose.landmarks[_RIGHT_SHOULDER]

        # Center is the torso midpoint (between shoulders and hips)
        mid_x = (lh.x + rh.x + ls.x + rs.x) * 0.25
        mid_y = (lh.y + rh.y + ls.y + rs.y) * 0.25
        self._center = landmark_to_pixel(lh.__class__(mid_x, mid_y, 0.0), frame_w, frame_h)

        # Scale size based on shoulder span
        shoulder_span_x = abs(ls.x - rs.x) * frame_w
        self._radius_x = max(50.0, shoulder_span_x * 1.5)
        self._radius_y = max(25.0, shoulder_span_x * 0.6)

    def _reset(self) -> None:
        self.state = WaterState.IDLE
        self._age = 0.0
        self._selected_claim = None
