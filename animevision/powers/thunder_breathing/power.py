"""Pose-only Thunder Breathing state machine."""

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
    """Charge from a raised wrist and release a full-frame lightning strike."""

    name = "thunder_breathing"
    display_name = "Thunder Breathing"
    version = "1.0.0"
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

    def setup(self, ctx: PowerContext) -> None:
        """Load plugin settings and allocate reusable lightning geometry."""
        super().setup(ctx)
        settings = self._config("", {})
        self._cfg = settings if isinstance(settings, dict) else {}
        self._visuals = ThunderVisuals(self._cfg)
        self._reset()

    def teardown(self) -> None:
        """Clear transient state when switching powers."""
        self._reset()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance the raised-wrist charge and lightning strike phases."""
        del hands
        step = max(0.0, dt)
        self._age += step
        raised = self._raised_wrist(pose)

        if self.state is ThunderState.IDLE and raised is not None:
            self.state = ThunderState.CHARGING
            self._age = 0.0
            self._origin = raised
            return
        if self.state is ThunderState.CHARGING:
            if raised is None:
                self._reset()
                return
            self._origin = raised
            self._emit_particles(step)
            if self._age >= self._number("charge_duration"):
                self.state = ThunderState.STRIKING
                self._age = 0.0
            return
        if self.state is ThunderState.STRIKING:
            self._emit_particles(step)
            if self._age >= self._number("strike_duration"):
                self.state = ThunderState.RECOVER
                self._age = 0.0
            return
        if self.state is ThunderState.RECOVER and self._age >= self._number("recover_duration"):
            self._reset()

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render lightning exclusively to the shared RGBA overlay."""
        if self._visuals is None:
            return
        if self.state is ThunderState.CHARGING:
            duration = max(self._number("charge_duration"), 1e-6)
            self._visuals.charge(overlay_rgba, self._origin, min(1.0, self._age / duration))
        elif self.state is ThunderState.STRIKING:
            self._visuals.strike(overlay_rgba, self._origin, self._direction, self._age)

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Release a strike immediately for deterministic previews."""
        length = math.hypot(*direction)
        if length <= 1e-6:
            return
        self._origin = (int(origin[0]), int(origin[1]))
        self._direction = (direction[0] / length, direction[1] / length)
        self.state = ThunderState.STRIKING
        self._age = 0.0

    def status(self) -> dict[str, Any]:
        """Expose the active phase to the HUD."""
        return {"state": self.state.value}

    def cooldown_fraction(self) -> float:
        """Return phase progress for the HUD bar."""
        if self.state is ThunderState.CHARGING:
            return min(1.0, self._age / max(self._number("charge_duration"), 1e-6))
        if self.state is ThunderState.RECOVER:
            return min(1.0, self._age / max(self._number("recover_duration"), 1e-6))
        return 1.0

    def get_screen_offset(self) -> tuple[float, float]:
        """Return a sharp deterministic shake during the strike."""
        if self.state is not ThunderState.STRIKING:
            return 0.0, 0.0
        strength = self._number("screen_shake")
        return math.sin(self._age * 61.0) * strength, math.cos(self._age * 47.0) * strength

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
