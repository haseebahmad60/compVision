"""Pose-only Domain Expansion state machine."""

from __future__ import annotations

import math
from enum import StrEnum
from typing import TYPE_CHECKING, Any

import numpy as np

from animevision.powers.base_power import BasePower
from animevision.powers.domain_expansion.visuals import DomainVisuals
from animevision.utils.geometry import landmark_to_pixel
from animevision.vision.base_tracker import Landmark

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["DomainExpansionPower", "DomainState"]

_LEFT_SHOULDER = 11
_RIGHT_SHOULDER = 12
_LEFT_WRIST = 15
_RIGHT_WRIST = 16


class DomainState(StrEnum):
    """Domain Expansion animation states."""

    IDLE = "idle"
    HOLDING = "holding"
    ACTIVE = "active"
    RECOVER = "recover"


class DomainExpansionPower(BasePower):
    """Open a timed full-screen domain after holding an arms-wide pose."""

    name = "domain_expansion"
    display_name = "Domain Expansion"
    version = "1.0.0"
    needs_hands = False
    needs_pose = True

    def __init__(self) -> None:
        """Create an inactive domain."""
        super().__init__()
        self.state = DomainState.IDLE
        self._age = 0.0
        self._center = (0, 0)
        self._cfg: dict[str, Any] = {}
        self._visuals: DomainVisuals | None = None

    def setup(self, ctx: PowerContext) -> None:
        """Load settings and center the effect for the current frame size."""
        super().setup(ctx)
        settings = self._config("", {})
        self._cfg = settings if isinstance(settings, dict) else {}
        self._visuals = DomainVisuals(self._cfg)
        self._center = (ctx.frame_size[0] // 2, ctx.frame_size[1] // 2)
        self._reset()

    def teardown(self) -> None:
        """Clear transient state when switching powers."""
        self._reset()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance the arms-wide hold and timed domain phases."""
        del hands
        self._age += max(0.0, dt)
        trigger = self._arms_wide(pose)

        if self.state is DomainState.IDLE and trigger is not None:
            self.state = DomainState.HOLDING
            self._center = trigger
            self._age = 0.0
            return
        if self.state is DomainState.HOLDING:
            if trigger is None:
                self._reset()
                return
            self._center = trigger
            if self._age >= self._number("hold_duration"):
                self.state = DomainState.ACTIVE
                self._age = 0.0
                self._activate_domain()
            return
        if self.state is DomainState.ACTIVE and self._age >= self._number("active_duration"):
            self.state = DomainState.RECOVER
            self._age = 0.0
            return
        if self.state is DomainState.RECOVER and self._age >= self._number("recover_duration"):
            self._reset()

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render the domain exclusively to the shared RGBA overlay."""
        if self._visuals is None:
            return
        if self.state is DomainState.HOLDING:
            duration = max(self._number("hold_duration"), 1e-6)
            self._visuals.charging(overlay_rgba, self._center, min(1.0, self._age / duration))
        elif self.state is DomainState.ACTIVE:
            self._visuals.active(overlay_rgba, self._center, self._age)
        elif self.state is DomainState.RECOVER:
            duration = max(self._number("recover_duration"), 1e-6)
            self._visuals.recovery(overlay_rgba, self._center, 1.0 - self._age / duration)

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Open the domain immediately for deterministic previews."""
        del direction
        self._center = (int(origin[0]), int(origin[1]))
        self.state = DomainState.ACTIVE
        self._age = 0.0
        self._activate_domain()

    def status(self) -> dict[str, Any]:
        """Expose the active phase to the HUD."""
        return {"state": self.state.value}

    def cooldown_fraction(self) -> float:
        """Return phase progress for the HUD bar."""
        if self.state is DomainState.HOLDING:
            return min(1.0, self._age / max(self._number("hold_duration"), 1e-6))
        if self.state is DomainState.RECOVER:
            return min(1.0, self._age / max(self._number("recover_duration"), 1e-6))
        return 1.0

    def get_screen_offset(self) -> tuple[float, float]:
        """Return subtle deterministic camera shake while the domain is open."""
        if self.state is not DomainState.ACTIVE:
            return 0.0, 0.0
        strength = self._number("screen_shake") * max(0.0, 1.0 - self._age)
        return math.sin(self._age * 31.0) * strength, math.cos(self._age * 27.0) * strength

    def _arms_wide(self, pose: PoseResult | None) -> tuple[int, int] | None:
        if self.ctx is None or pose is None or not pose.detected:
            return None
        if len(pose.landmarks) <= _RIGHT_WRIST:
            return None
        left_shoulder = pose.landmarks[_LEFT_SHOULDER]
        right_shoulder = pose.landmarks[_RIGHT_SHOULDER]
        left_wrist = pose.landmarks[_LEFT_WRIST]
        right_wrist = pose.landmarks[_RIGHT_WRIST]
        shoulder_span = max(
            1e-6,
            math.dist(
                (left_shoulder.x, left_shoulder.y),
                (right_shoulder.x, right_shoulder.y),
            ),
        )
        wrist_span = math.dist((left_wrist.x, left_wrist.y), (right_wrist.x, right_wrist.y))
        if wrist_span / shoulder_span < self._number("trigger_arm_span_ratio"):
            return None
        center_x = (left_shoulder.x + right_shoulder.x) * 0.5
        center_y = (left_shoulder.y + right_shoulder.y) * 0.5 + self._number(
            "center_y_offset"
        )
        return landmark_to_pixel(Landmark(center_x, center_y, 0.0), *self.ctx.frame_size)

    def _number(self, name: str) -> float:
        value = self._cfg.get(name, 0.0)
        return float(value) if isinstance(value, int | float) else 0.0

    def _reset(self) -> None:
        self.state = DomainState.IDLE
        self._age = 0.0
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            p_fx.contrast = 1.0
            p_fx.saturation = 1.0
            p_fx.brightness = 1.0
            p_fx.color_tint = (255, 255, 255)

    def _activate_domain(self) -> None:
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            p_fx.contrast = 1.45
            p_fx.saturation = 0.25
            p_fx.brightness = 0.95
            p_fx.color_tint = (200, 180, 180)

            p_fx.trigger_shake(amplitude=22.0, frequency=30.0, decay=6.0)
            p_fx.trigger_flash(color=(255, 255, 255), alpha=0.95, decay=5.0)
            p_fx.trigger_zoom(target=1.15, speed=6.0, decay=4.0)
            p_fx.trigger_shockwave(center=self._center, max_radius=600.0, speed=900.0)
