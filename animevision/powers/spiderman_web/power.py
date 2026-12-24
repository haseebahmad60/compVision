"""Spider-Man web shooter power."""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

from animevision.core.events import GestureEndedEvent, GestureStartedEvent
from animevision.gesture.gesture_types import GestureType
from animevision.powers.base_power import BasePower
from animevision.renderer.effects.elastic_web import ElasticWebEffect
from animevision.renderer.effects.web_impact import WebImpactEffect
from animevision.renderer.effects.web_muzzle import WebMuzzleEffect
from animevision.renderer.effects.web_projectile import WebProjectileEffect
from animevision.utils.geometry import landmark_to_pixel

if TYPE_CHECKING:
    from animevision.core.events import Event
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["SpiderWebPower"]

_INDEX_FINGERTIP = 8  # MediaPipe hand landmark index for index finger tip
_WRIST = 0  # MediaPipe hand landmark index for wrist


class SpiderWebPower(BasePower):
    """Fires a web projectile from the index finger when the POINT gesture is detected."""

    name = "spiderman_web"
    display_name = "Spider-Man Web"
    version = "1.0.0"
    min_api = 1

    def __init__(self) -> None:
        """Create the power."""
        super().__init__()
        self._cooldown_duration = 0.5
        self._cooldown_remaining = 0.0
        # Caches latest wrist_pixel and index_fingertip_pixel by handedness
        self._cached_hands: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {}
        self._prev_fingertips: dict[str, tuple[float, float]] = {}
        self._fingertip_velocity: dict[str, tuple[float, float]] = {}

        self._active_web: ElasticWebEffect | None = None
        self._state = "IDLE"  # "IDLE", "FLYING", "ATTACHED", "PULLING"
        self._anchor_pos: tuple[float, float] | None = None
        self._attach_hand: str | None = None
        self._baseline_distance = 0.0

        # M5D swing physics & camera shake
        self._initial_fingertip: tuple[float, float] | None = None
        self._offset_x = 0.0
        self._offset_y = 0.0
        self._shake_intensity = 0.0
        self._hand_lost_time = 0.0

    def setup(self, ctx: PowerContext) -> None:
        """Subscribe to gesture start/end events."""
        super().setup(ctx)
        self._cooldown_duration = self._power_config_float("cooldown_duration", 0.5)
        self._cooldown_remaining = 0.0
        self._cached_hands.clear()
        self._prev_fingertips.clear()
        self._fingertip_velocity.clear()
        self._state = "IDLE"
        self._active_web = None
        self._anchor_pos = None
        self._attach_hand = None
        self._initial_fingertip = None
        self._offset_x = 0.0
        self._offset_y = 0.0
        self._shake_intensity = 0.0
        self._hand_lost_time = 0.0
        self.ctx.events.subscribe(GestureStartedEvent, self._on_gesture_started)
        self.ctx.events.subscribe(GestureEndedEvent, self._on_gesture_ended)
        self._load_audio()

    def teardown(self) -> None:
        """Unsubscribe from events and cleanup active effects."""
        if self.ctx:
            self.ctx.events.unsubscribe(GestureStartedEvent, self._on_gesture_started)
            self.ctx.events.unsubscribe(GestureEndedEvent, self._on_gesture_ended)
        self._reset_web()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Cache hand landmarks, check tension, apply swing physics, and tick cooldown."""
        if self._cooldown_remaining > 0.0:
            self._cooldown_remaining = max(0.0, self._cooldown_remaining - dt)

        # Decay shake intensity over time
        self._shake_intensity = max(0.0, self._shake_intensity - dt * 35.0)

        # Cache coordinates for any detected hand.
        # HandResult only pre-computes wrist_pixel (landmark 0).
        # Index fingertip (landmark 8) must be derived from hand.landmarks.
        current_hands: set[str] = set()
        for hand in hands:
            if hand.detected and len(hand.landmarks) > _INDEX_FINGERTIP:
                current_hands.add(hand.handedness)
                frame_w, frame_h = self.ctx.frame_size if self.ctx else (1280, 720)
                index_tip_pixel = landmark_to_pixel(
                    hand.landmarks[_INDEX_FINGERTIP], frame_w, frame_h
                )
                self._cached_hands[hand.handedness] = (hand.wrist_pixel, index_tip_pixel)
                prev_tip = self._prev_fingertips.get(hand.handedness)
                if prev_tip is not None and dt > 0.0:
                    velocity = (
                        (index_tip_pixel[0] - prev_tip[0]) / dt,
                        (index_tip_pixel[1] - prev_tip[1]) / dt,
                    )
                else:
                    velocity = (0.0, 0.0)
                self._fingertip_velocity[hand.handedness] = velocity
                self._prev_fingertips[hand.handedness] = index_tip_pixel
        for handedness in set(self._cached_hands) - current_hands:
            self._cached_hands.pop(handedness, None)
            self._prev_fingertips.pop(handedness, None)
            self._fingertip_velocity.pop(handedness, None)

        # If we have an active web, monitor distance for tension
        if self._state in ("ATTACHED", "PULLING") and self._active_web is not None:
            fingertip = self._get_cached_fingertip(self._attach_hand)
            if fingertip is None:
                self._hand_lost_time += dt
                if self._hand_lost_time > 0.4:
                    self._reset_web()
                return
            else:
                self._hand_lost_time = 0.0

            # Compute current distance to anchor
            ax, ay = self._anchor_pos
            fx, fy = fingertip
            dist = math.hypot(fx - ax, fy - ay)

            # If hand pulled back past threshold (+100px from baseline), trigger PULLING
            if dist > self._baseline_distance + 80.0:
                self._state = "PULLING"
                self._active_web.set_tension(1.0)
                if self.ctx and self.ctx.post_fx:
                    self.ctx.post_fx.trigger_zoom(target=1.06, speed=4.0, decay=2.0)
            else:
                self._state = "ATTACHED"
                self._active_web.set_tension(0.0)

            # Update swing offset targets (spring physics simulation)
            if self._initial_fingertip is not None:
                velocity = self._fingertip_velocity.get(self._attach_hand, (0.0, 0.0))
                target_x = (fx - self._initial_fingertip[0]) * 0.72 + velocity[0] * 0.018
                target_y = (fy - self._initial_fingertip[1]) * 0.72 + velocity[1] * 0.018
                # Lerp spring simulation (high frequency) with integration safety limit
                factor_follow = min(1.0, dt * 10.0)
                self._offset_x += (target_x - self._offset_x) * factor_follow
                self._offset_y += (target_y - self._offset_y) * factor_follow
        else:
            # Lerp return offset back to center
            factor_return = min(1.0, dt * 12.0)
            self._offset_x += (0.0 - self._offset_x) * factor_return
            self._offset_y += (0.0 - self._offset_y) * factor_return
            if abs(self._offset_x) < 0.1:
                self._offset_x = 0.0
            if abs(self._offset_y) < 0.1:
                self._offset_y = 0.0

        if self.ctx and self.ctx.post_fx:
            self.ctx.post_fx.swing_offset = (self._offset_x, self._offset_y)

    def _get_cached_fingertip(self, handedness: str | None) -> tuple[float, float] | None:
        """Get the cached fingertip position for a specific hand."""
        if handedness is None:
            return None
        cached = self._cached_hands.get(handedness)
        if cached is None:
            return None
        return cached[1]

    def _on_gesture_started(self, event: Event) -> None:
        """Fires when a gesture starts."""
        if not isinstance(event, GestureStartedEvent):
            return

        if event.gesture != GestureType.POINT:
            return

        # Trigger only if we are idle and off cooldown
        if self._state != "IDLE" or self._cooldown_remaining > 0.0:
            return

        # Fetch cached positions for this hand
        cached = self._cached_hands.get(event.handedness)
        if not cached:
            return

        wrist, index = cached
        wx, wy = wrist
        ix, iy = index

        # Compute direction vector
        dx = ix - wx
        dy = iy - wy
        dist = math.hypot(dx, dy)

        # If direction is too small, do not fire
        if dist < 10.0:
            return

        # Normalize direction
        ndx = dx / dist
        ndy = dy / dist

        # Velocity of projectile (e.g. 1500 pixels per second)
        velocity = self._fingertip_velocity.get(event.handedness, (0.0, 0.0))
        velocity_mag = math.hypot(velocity[0], velocity[1])
        if velocity_mag > 80.0:
            vnx = velocity[0] / velocity_mag
            vny = velocity[1] / velocity_mag
            ndx = ndx * 0.78 + vnx * 0.22
            ndy = ndy * 0.78 + vny * 0.22
            blended_dist = math.hypot(ndx, ndy)
            ndx = ndx / blended_dist
            ndy = ndy / blended_dist

        speed = self._power_config_float("web_projectile_speed", 1900.0)
        if self.ctx:
            motion_boost = min(
                self._power_config_float("web_max_motion_boost", 650.0),
                velocity_mag * self._power_config_float("web_motion_boost", 0.35),
            )
            speed += motion_boost
        vx = ndx * speed
        vy = ndy * speed

        # Spawn projectile at the index fingertip position
        if self.ctx:
            self._state = "FLYING"
            self._attach_hand = event.handedness
            self._cooldown_remaining = self._cooldown_duration
            self.ctx.effects.spawn(
                WebMuzzleEffect(
                    origin=(ix, iy),
                    direction=(ndx, ndy),
                    radius=self._power_config_float("web_muzzle_radius", 34.0),
                )
            )
            projectile = WebProjectileEffect(
                x=ix,
                y=iy,
                vx=vx,
                vy=vy,
                particle_system=self.ctx.particles,
                lifetime=self._power_config_float("web_lifetime", 1.2),
                on_attach=self._on_attach,
                frame_size=self.ctx.frame_size,
                glow_radius=int(self._power_config_float("web_glow_radius", 22.0)),
                trail_particles=int(self._power_config_float("web_trail_particles", 9.0)),
            )
            self.ctx.effects.spawn(projectile)
            self._play_fire_sound()
            if self.ctx.post_fx:
                self.ctx.post_fx.trigger_shake(amplitude=4.0, frequency=24.0, decay=4.0)
                self.ctx.post_fx.trigger_zoom(target=1.03, speed=4.0, decay=3.0)

    def _on_attach(self, x: float, y: float) -> None:
        """Fires when the web projectile attaches to a boundary."""
        if self._state != "FLYING" or self._attach_hand is None:
            return

        self._state = "ATTACHED"
        self._anchor_pos = (x, y)
        self._shake_intensity = 8.0  # initial attachment jolt
        if self.ctx and self.ctx.post_fx:
            self.ctx.post_fx.trigger_shake(amplitude=8.0, frequency=30.0, decay=5.0)

        # Compute initial baseline distance and record initial fingertip position
        fingertip = self._get_cached_fingertip(self._attach_hand)
        if fingertip:
            self._baseline_distance = math.hypot(fingertip[0] - x, fingertip[1] - y)
            self._initial_fingertip = fingertip
        else:
            self._baseline_distance = 200.0
            self._initial_fingertip = (x, y)

        # Spawn the elastic web effect
        if self.ctx:
            self.ctx.effects.spawn(
                WebImpactEffect(
                    x,
                    y,
                    radius=self._power_config_float("web_impact_radius", 92.0),
                )
            )

            def get_pos_fn() -> tuple[float, float] | None:
                return self._get_cached_fingertip(self._attach_hand)

            self._active_web = ElasticWebEffect(
                x,
                y,
                get_pos_fn,
                self.ctx.particles,
                strand_count=int(self._power_config_float("web_strand_count", 5.0)),
                thickness=int(self._power_config_float("web_thickness", 3.0)),
            )
            self.ctx.effects.spawn(self._active_web)

    def _on_gesture_ended(self, event: Event) -> None:
        """Fires when a gesture ends."""
        if not isinstance(event, GestureEndedEvent):
            return

        if event.gesture == GestureType.POINT and event.handedness == self._attach_hand:
            self._reset_web()

    def _reset_web(self) -> None:
        """Snap active web effect and return to IDLE."""
        if self._active_web is not None:
            self._active_web.snap()
            self._active_web = None
        self._state = "IDLE"
        self._anchor_pos = None
        self._attach_hand = None
        self._initial_fingertip = None
        self._shake_intensity = 15.0  # release snap-back shake
        if self.ctx and self.ctx.post_fx:
            self.ctx.post_fx.trigger_shake(amplitude=15.0, frequency=35.0, decay=6.0)

    def get_screen_offset(self) -> tuple[float, float]:
        """Return the current screen offset including swing displacement and camera shake."""
        ox, oy = self._offset_x, self._offset_y
        if self._shake_intensity > 0.0:
            ox += random.uniform(-self._shake_intensity, self._shake_intensity)
            oy += random.uniform(-self._shake_intensity, self._shake_intensity)
        return ox, oy

    def cooldown_fraction(self) -> float:
        """Return the cooldown status (0.0 = completely on cooldown, 1.0 = fully ready)."""
        if self._cooldown_remaining <= 0.0:
            return 1.0
        return 1.0 - (self._cooldown_remaining / self._cooldown_duration)

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Keyboard debug fallback: fire a web from *origin* in *direction* (normalized)."""
        if self._state != "IDLE" or self._cooldown_remaining > 0.0:
            return
        if not self.ctx:
            return
        dx, dy = direction
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return
        ndx, ndy = dx / dist, dy / dist
        speed = self._power_config_float("web_projectile_speed", 1900.0)
        self._state = "FLYING"
        self._attach_hand = None
        self._cooldown_remaining = self._cooldown_duration
        self.ctx.effects.spawn(
            WebMuzzleEffect(
                origin=origin,
                direction=(ndx, ndy),
                radius=self._power_config_float("web_muzzle_radius", 34.0),
            )
        )
        projectile = WebProjectileEffect(
            x=origin[0],
            y=origin[1],
            vx=ndx * speed,
            vy=ndy * speed,
            particle_system=self.ctx.particles,
            lifetime=self._power_config_float("web_lifetime", 1.2),
            on_attach=self._on_attach,
            frame_size=self.ctx.frame_size,
            glow_radius=int(self._power_config_float("web_glow_radius", 22.0)),
            trail_particles=int(self._power_config_float("web_trail_particles", 9.0)),
        )
        self.ctx.effects.spawn(projectile)
        self._play_fire_sound()
        if self.ctx.post_fx:
            self.ctx.post_fx.trigger_shake(amplitude=4.0, frequency=24.0, decay=4.0)
            self.ctx.post_fx.trigger_zoom(target=1.03, speed=4.0, decay=3.0)

    def _power_config_float(self, name: str, default: float) -> float:
        """Read a numeric power setting, tolerating test doubles."""
        if self.ctx is None:
            return default
        value = self._config(name, default)
        if isinstance(value, int | float):
            return float(value)
        return default

    def _load_audio(self) -> None:
        """Preload the optional web shot sound once during setup."""
        if self.ctx is None or self.ctx.audio is None or self.ctx.assets is None:
            return
        try:
            path = self.ctx.assets.sound_path("spiderman_web/fire.wav")
        except FileNotFoundError:
            return
        if self.ctx.audio.load("spiderman_web_fire", path):
            volume = self._power_config_float("sound_volume", 0.72)
            self.ctx.audio.set_volume("spiderman_web_fire", volume)

    def _play_fire_sound(self) -> None:
        """Play the cached web shot without blocking visual updates."""
        if self.ctx and self.ctx.audio:
            self.ctx.audio.play("spiderman_web_fire")
