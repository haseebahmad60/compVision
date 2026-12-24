"""Pose/hand-driven Whirlpool power plugin."""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING, Any

import numpy as np

from animevision.powers.base_power import BasePower
from animevision.powers.water_wheel.power import WaterState
from animevision.powers.whirlpool.gestures import classify_whirlpool
from animevision.powers.whirlpool.visuals import WhirlpoolVisuals

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["WhirlpoolPower"]


class WhirlpoolPower(BasePower):
    """Detect two-hand rotation to charge and release a bounded water vortex funnel."""

    name = "whirlpool"
    display_name = "Whirlpool"
    version = "1.0.0"
    needs_hands = True
    needs_pose = False

    def __init__(self) -> None:
        """Create an inactive whirlpool power and allocate rotation deque."""
        super().__init__()
        self.state = WaterState.IDLE
        self._age = 0.0
        self._center = (0.0, 0.0)
        self._cfg: dict[str, Any] = {}
        self._visuals: WhirlpoolVisuals | None = None
        self._selected_claim = None
        self._cooldown_remaining = 0.0

        # Rotate history tracker
        self._angle_history: deque[float] = deque(maxlen=20)

    def setup(self, ctx: PowerContext) -> None:
        """Load power settings and allocate drawing templates."""
        super().setup(ctx)
        self._cfg = self._config("", {})
        if not isinstance(self._cfg, dict):
            self._cfg = {}

        # Reset deque bounds dynamically based on config window size
        hist_size = int(self._cfg.get("trigger_history_size", 20))
        self._angle_history = deque(maxlen=hist_size)

        self._visuals = WhirlpoolVisuals(self._cfg)
        self._reset()

    def teardown(self) -> None:
        """Reset visual states on plugin disable."""
        self._reset()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance the rotation-based vortex state machine."""
        del pose
        step = max(0.0, dt)
        self._age += step

        # Cooldown management
        if self._cooldown_remaining > 0.0:
            self._cooldown_remaining = max(0.0, self._cooldown_remaining - step)

        # Classify current gesture claims
        claim = classify_whirlpool(hands, self._cfg, self._angle_history)

        # IDLE -> CHARGING
        if self.state is WaterState.IDLE:
            if claim is not None and self._cooldown_remaining <= 0.0:
                self._update_hands_center(hands)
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
            self._update_hands_center(hands)

            # Requires 0.8 seconds of sustained rotation to trigger
            charge_duration = 0.80
            if self._age >= charge_duration:
                self._fire_strike()
            return

        # ACTIVE (Striking)
        if self.state is WaterState.STRIKING:
            self._update_hands_center(hands)
            strike_dur = float(self._cfg.get("strike_duration", 1.20))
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
        """Render water vortex graphics to the overlay."""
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
            self._visuals.draw_vortex(
                overlay_rgba,
                self._center,
                self._age,
                self.ctx.particles,
            )

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Force a water vortex strike immediately for previews and benchmarks."""
        del direction
        self._center = origin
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
            total_cooldown = float(self._cfg.get("cooldown_duration", 1.8))
            return 1.0 - (self._cooldown_remaining / max(0.01, total_cooldown))
        return 1.0

    def _fire_strike(self) -> None:
        self.state = WaterState.STRIKING
        self._age = 0.0
        self._cooldown_remaining = float(self._cfg.get("cooldown_duration", 1.8))

        # Trigger cinematic feedback
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            ampl = float(self._cfg.get("recoil_amplitude", 15.0))
            freq = float(self._cfg.get("recoil_frequency", 28.0))
            decay = float(self._cfg.get("recoil_decay", 4.5))
            zoom = float(self._cfg.get("recoil_zoom", 1.10))
            flash_decay = float(self._cfg.get("recoil_flash_decay", 3.5))

            p_fx.trigger_shake(amplitude=ampl, frequency=freq, decay=decay)
            p_fx.trigger_flash(color=(255, 210, 120), alpha=0.85, decay=flash_decay)  # Cyan-blue flash
            p_fx.trigger_zoom(target=zoom, speed=5.0, decay=decay)
            p_fx.trigger_shockwave(
                center=(int(self._center[0]), int(self._center[1])),
                max_radius=400.0,
                speed=800.0,
            )

        # Play strike sound
        if self.ctx and self.ctx.audio:
            self.ctx.audio.play("web_fire")

    def _update_hands_center(self, hands: list[HandResult]) -> None:
        if self.ctx is None:
            return
        detected_hands = [h for h in hands if h.detected]
        if len(detected_hands) < 2:
            return

        w_left = detected_hands[0].landmarks[0]
        w_right = detected_hands[1].landmarks[0]

        frame_w, frame_h = self.ctx.frame_size
        self._center = (
            (w_left.x + w_right.x) * 0.5 * frame_w,
            (w_left.y + w_right.y) * 0.5 * frame_h,
        )

    def _reset(self) -> None:
        self.state = WaterState.IDLE
        self._age = 0.0
        self._selected_claim = None
        self._angle_history.clear()
