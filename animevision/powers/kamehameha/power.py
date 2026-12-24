"""Cinematic, time-driven two-hand Kamehameha power."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import numpy as np

from animevision.powers.base_power import BasePower
from animevision.powers.kamehameha.gestures import (
    KamehamehaState,
    extract_palms,
    palm_distance,
)
from animevision.powers.kamehameha.visuals import CONFIG_KEYS, KamehamehaVisuals

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["KamehamehaPower"]

class KamehamehaPower(BasePower):
    """Charge between two palms, release a sustained energy beam, then recover."""

    name = "kamehameha"
    display_name = "Kamehameha"
    version = "1.0.0"
    min_api = 1
    needs_hands = True
    needs_pose = False

    def __init__(self) -> None:
        """Create an idle power with no allocated visual state."""
        super().__init__()
        self.state = KamehamehaState.IDLE
        self.charge = 0.0
        self._state_age = 0.0
        self._lost_age = 0.0
        self._particle_budget = 0.0
        self._palms: tuple[tuple[int, int], tuple[int, int]] | None = None
        self._origin = (0, 0)
        self._direction = (0.0, -1.0)
        self._cfg: dict[str, Any] = {}
        self._visuals: KamehamehaVisuals | None = None

    def setup(self, ctx: PowerContext) -> None:
        """Load plugin settings and reset the state machine."""
        super().setup(ctx)
        self._cfg = {key: self._config(key, 0.0) for key in CONFIG_KEYS}
        self._visuals = KamehamehaVisuals(self._cfg)
        self._reset()
        self._load_audio()

    def teardown(self) -> None:
        """Stop power-owned audio and clear all transient state."""
        if self.ctx and self.ctx.audio:
            self.ctx.audio.stop("kamehameha_charge")
            self.ctx.audio.stop("kamehameha_fire")
        self._reset()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance the state machine using two-hand geometry and elapsed time."""
        del pose
        step = max(0.0, dt)
        self._state_age += step
        palms = extract_palms(hands, self.ctx.frame_size) if self.ctx else None

        if self.state is KamehamehaState.IDLE:
            if palms and palm_distance(palms) <= self._number("charge_start_distance"):
                self.state = KamehamehaState.CHARGING
                self._state_age = 0.0
                self._palms = palms
                self._play("kamehameha_charge")
            return

        if self.state is KamehamehaState.CHARGING:
            self._update_charging(palms, step)
        elif self.state is KamehamehaState.FIRING:
            self._spawn_particles(step, firing=True)
            if self._state_age >= self._number("fire_duration"):
                self.state = KamehamehaState.RECOVER
                self._state_age = 0.0
        elif self.state is KamehamehaState.RECOVER:
            if self._state_age >= self._number("recover_duration"):
                self._reset()

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render charge aura or sustained beam only to the RGBA overlay."""
        if self.state is KamehamehaState.CHARGING and self._palms:
            assert self._visuals is not None
            self._visuals.draw_charge(overlay_rgba, self._palms, self.charge, self._state_age)
        elif self.state is KamehamehaState.FIRING and self._visuals:
            self._visuals.draw_beam(overlay_rgba, self._origin, self._direction, self._state_age)
        elif self.state is KamehamehaState.RECOVER and self._visuals:
            self._visuals.draw_recovery(overlay_rgba, self._origin, self._state_age)

    def status(self) -> dict[str, Any]:
        """Expose state and charge progress for presentation."""
        return {"state": self.state.value, "charge": self.charge}

    def cooldown_fraction(self) -> float:
        """Return charge progress for the existing HUD progress bar."""
        if self.state is KamehamehaState.CHARGING:
            return self.charge
        if self.state is KamehamehaState.RECOVER:
            duration = max(self._number("recover_duration"), 1e-6)
            return min(1.0, self._state_age / duration)
        return 1.0

    def get_screen_offset(self) -> tuple[float, float]:
        """Return a bounded deterministic shake while the beam is firing."""
        if self.state is not KamehamehaState.FIRING:
            return 0.0, 0.0
        strength = self._number("screen_shake") * (1.0 - self._state_age / max(
            self._number("fire_duration"), 1e-6
        ))
        return math.sin(self._state_age * 47.0) * strength, math.cos(self._state_age * 37.0) * strength

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Start a fully charged beam for keyboard/demo verification."""
        length = math.hypot(*direction)
        if length <= 1e-6:
            return
        self.charge = 1.0
        self._origin = (int(origin[0]), int(origin[1]))
        self._direction = (direction[0] / length, direction[1] / length)
        self.state = KamehamehaState.FIRING
        self._state_age = 0.0
        self._play("kamehameha_fire")

        # Trigger post fx recoil on fire
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            p_fx.trigger_shake(amplitude=18.0, frequency=36.0, decay=6.0)
            p_fx.trigger_flash(color=(255, 255, 255), alpha=0.9, decay=4.0)
            p_fx.trigger_zoom(target=1.12, speed=8.0, decay=5.0)
            p_fx.trigger_shockwave(center=self._origin, max_radius=400.0, speed=850.0)

    def _update_charging(
        self,
        palms: tuple[tuple[int, int], tuple[int, int]] | None,
        dt: float,
    ) -> None:
        if palms is None:
            self._lost_age += dt
            if self.charge >= 1.0 and self._lost_age >= self._number("hand_lost_grace"):
                self._begin_firing()
            elif self._lost_age >= self._number("hand_lost_grace"):
                self._reset()
            return

        self._lost_age = 0.0
        self._palms = palms
        distance = palm_distance(palms)
        if self.charge >= 1.0 and distance >= self._number("charge_release_distance"):
            self._begin_firing()
            return
        if distance <= self._number("charge_release_distance"):
            duration = max(self._number("charge_duration"), 1e-6)
            self.charge = min(1.0, self.charge + dt / duration)
            self._spawn_particles(dt, firing=False)
        else:
            self._reset()

    def _begin_firing(self) -> None:
        if self._palms is None:
            return
        left, right = self._palms
        self._origin = ((left[0] + right[0]) // 2, (left[1] + right[1]) // 2)
        dx = right[0] - left[0]
        dy = right[1] - left[1]
        normal = math.hypot(dx, dy)
        self._direction = (0.0, -1.0) if normal <= 1e-6 else (-dy / normal, dx / normal)
        if self._direction[1] > 0.0:
            self._direction = (-self._direction[0], -self._direction[1])
        self.state = KamehamehaState.FIRING
        self._state_age = 0.0
        self._play("kamehameha_fire")

        # Trigger post fx recoil on fire
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            p_fx.trigger_shake(amplitude=18.0, frequency=36.0, decay=6.0)
            p_fx.trigger_flash(color=(255, 255, 255), alpha=0.9, decay=4.0)
            p_fx.trigger_zoom(target=1.12, speed=8.0, decay=5.0)
            p_fx.trigger_shockwave(center=self._origin, max_radius=400.0, speed=850.0)

    def _spawn_particles(self, dt: float, *, firing: bool) -> None:
        if self.ctx is None or self._palms is None:
            return
        self._particle_budget += dt * self._number("particle_rate")
        count = min(int(self._particle_budget), 8)
        self._particle_budget -= count
        left, right = self._palms
        center = ((left[0] + right[0]) / 2, (left[1] + right[1]) / 2)
        color = self._color("beam_color" if firing else "charge_color")
        for index in range(count):
            angle = self._state_age * 11.0 + index * 2.399
            speed = self._number("particle_speed")
            self.ctx.particles.spawn(
                center[0],
                center[1],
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

    def _color(self, name: str) -> tuple[int, int, int]:
        value = self._cfg.get(name, [255, 255, 255])
        if isinstance(value, list) and len(value) == 3:
            return tuple(int(max(0, min(255, channel))) for channel in value)
        return 255, 255, 255

    def _reset(self) -> None:
        self.state = KamehamehaState.IDLE
        self.charge = 0.0
        self._state_age = 0.0
        self._lost_age = 0.0
        self._particle_budget = 0.0
        self._palms = None

    def _load_audio(self) -> None:
        if self.ctx is None or self.ctx.audio is None or self.ctx.assets is None:
            return
        for name, filename in (
            ("kamehameha_charge", "kamehameha/charge.wav"),
            ("kamehameha_fire", "kamehameha/fire.wav"),
        ):
            try:
                path = self.ctx.assets.sound_path(filename)
            except FileNotFoundError:
                continue
            if self.ctx.audio.load(name, path):
                self.ctx.audio.set_volume(name, self._number("sound_volume"))

    def _play(self, name: str) -> None:
        if self.ctx and self.ctx.audio:
            self.ctx.audio.play(name)
