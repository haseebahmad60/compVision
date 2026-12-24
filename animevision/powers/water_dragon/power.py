"""Pose/hand-driven Water Dragon directional cast power plugin."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import numpy as np

from animevision.powers.base_power import BasePower
from animevision.powers.water_dragon.gestures import classify_water_dragon
from animevision.powers.water_dragon.visuals import WaterDragonVisuals
from animevision.powers.water_wheel.power import WaterState
from animevision.utils.geometry import landmark_to_pixel

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["WaterDragonPower"]

_LEFT_SHOULDER = 11
_RIGHT_SHOULDER = 12
_LEFT_HIP = 23
_RIGHT_HIP = 24


class WaterDragonPower(BasePower):
    """Charge a water vortex at the chest and launch a procedural undulating water dragon."""

    name = "water_dragon"
    display_name = "Water Dragon"
    version = "1.0.0"
    needs_hands = True
    needs_pose = True

    def __init__(self) -> None:
        """Create an inactive water dragon power."""
        super().__init__()
        self.state = WaterState.IDLE
        self._age = 0.0
        self._center = (0.0, 0.0)
        self._direction = (1.0, 0.0)
        self._prev_dist: float | None = None
        self._cfg: dict[str, Any] = {}
        self._visuals: WaterDragonVisuals | None = None
        self._selected_claim = None
        self._cooldown_remaining = 0.0

    def setup(self, ctx: PowerContext) -> None:
        """Load power settings and allocate drawing templates."""
        super().setup(ctx)
        self._cfg = self._config("", {})
        if not isinstance(self._cfg, dict):
            self._cfg = {}
        self._visuals = WaterDragonVisuals(self._cfg)
        self._reset()

    def teardown(self) -> None:
        """Reset visual states on plugin disable."""
        self._reset()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance the push-based water dragon state machine."""
        step = max(0.0, dt)
        self._age += step

        # Cooldown management
        if self._cooldown_remaining > 0.0:
            self._cooldown_remaining = max(0.0, self._cooldown_remaining - step)

        # Classify directional push gesture
        claim, current_dist, direction = classify_water_dragon(
            hands, pose, step, self._prev_dist, self._cfg
        )
        self._prev_dist = current_dist

        # IDLE -> CHARGING
        if self.state is WaterState.IDLE:
            min_wrist_dist = float(self._cfg.get("trigger_wrist_shoulder_dist", 0.25))
            # Wrists close to the chest/shoulder area
            if (
                current_dist > 0.0
                and current_dist < min_wrist_dist
                and self._cooldown_remaining <= 0.0
            ):
                self._update_torso_geometry(pose)
                self.state = WaterState.CHARGING
                self._age = 0.0
            return

        # CHARGING
        if self.state is WaterState.CHARGING:
            self._update_torso_geometry(pose)

            # Check for fast forward push trigger
            if claim is not None and direction is not None:
                self._selected_claim = claim
                self._direction = direction
                self._fire_strike()
                return

            # Cancel charging if wrists move too far out without triggering a high-speed push
            min_wrist_dist = float(self._cfg.get("trigger_wrist_shoulder_dist", 0.25))
            if current_dist >= min_wrist_dist * 1.8:
                self._reset()
            return

        # STRIKING (Dragon flying)
        if self.state is WaterState.STRIKING:
            strike_dur = float(self._cfg.get("strike_duration", 1.0))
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
        """Render water dragon overlay visuals to the canvas."""
        if self._visuals is None or self.ctx is None:
            return

        if self.state is WaterState.CHARGING:
            charge_duration = 0.80
            self._visuals.draw_charge(
                overlay_rgba,
                (int(self._center[0]), int(self._center[1])),
                min(1.0, self._age / charge_duration),
            )
        elif self.state is WaterState.STRIKING:
            self._visuals.draw_dragon(
                overlay_rgba,
                self._center,
                self._direction,
                self._age,
                self.ctx.particles,
            )

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Force a water dragon cast immediately for previews and benchmarks."""
        self._center = origin
        length = math.hypot(*direction)
        self._direction = (
            (direction[0] / length, direction[1] / length)
            if length > 1e-6
            else (1.0, 0.0)
        )
        self.state = WaterState.STRIKING
        self._age = 0.0

    def status(self) -> dict[str, Any]:
        """Expose current state details to the HUD."""
        return {
            "state": self.state.value,
            "confidence": self._selected_claim.confidence if self._selected_claim else 0.0,
        }

    def cooldown_fraction(self) -> float:
        """Return phase progress for the HUD bar."""
        if self.state is WaterState.CHARGING:
            return min(1.0, self._age / 0.80)
        if self.state is WaterState.RECOVER:
            recover_dur = max(0.01, float(self._cfg.get("recover_duration", 0.50)))
            return min(1.0, self._age / recover_dur)
        if self._cooldown_remaining > 0.0:
            total_cooldown = float(self._cfg.get("cooldown_duration", 2.0))
            return 1.0 - (self._cooldown_remaining / max(0.01, total_cooldown))
        return 1.0

    def _fire_strike(self) -> None:
        self.state = WaterState.STRIKING
        self._age = 0.0
        self._cooldown_remaining = float(self._cfg.get("cooldown_duration", 2.0))

        # Trigger cinematic feedback
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            ampl = float(self._cfg.get("recoil_amplitude", 18.0))
            freq = float(self._cfg.get("recoil_frequency", 26.0))
            decay = float(self._cfg.get("recoil_decay", 4.2))
            zoom = float(self._cfg.get("recoil_zoom", 1.12))
            flash_decay = float(self._cfg.get("recoil_flash_decay", 3.8))

            p_fx.trigger_shake(amplitude=ampl, frequency=freq, decay=decay)
            p_fx.trigger_flash(color=(255, 210, 120), alpha=0.90, decay=flash_decay)  # Cyan-blue flash
            p_fx.trigger_zoom(target=zoom, speed=5.0, decay=decay)
            p_fx.trigger_shockwave(
                center=(int(self._center[0]), int(self._center[1])),
                max_radius=420.0,
                speed=800.0,
            )

        # Play strike sound
        if self.ctx and self.ctx.audio:
            self.ctx.audio.play("web_fire")

    def _update_torso_geometry(self, pose: PoseResult | None) -> None:
        if self.ctx is None or pose is None or not pose.detected or len(pose.landmarks) <= _RIGHT_SHOULDER:
            return

        frame_w, frame_h = self.ctx.frame_size
        ls = pose.landmarks[_LEFT_SHOULDER]
        rs = pose.landmarks[_RIGHT_SHOULDER]

        # Anchor dragon launch center at chest midpoint
        mid_x = (ls.x + rs.x) * 0.5
        mid_y = (ls.y + rs.y) * 0.5
        self._center = landmark_to_pixel(ls.__class__(mid_x, mid_y, 0.0), frame_w, frame_h)

    def _reset(self) -> None:
        self.state = WaterState.IDLE
        self._age = 0.0
        self._prev_dist = None
        self._selected_claim = None
