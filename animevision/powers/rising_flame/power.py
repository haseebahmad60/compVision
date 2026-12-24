"""Rising Flame power plugin class."""

from __future__ import annotations

import math
import random
from enum import StrEnum
from typing import TYPE_CHECKING, Any

import cv2
import numpy as np

from animevision.powers.base_power import BasePower
from animevision.utils.geometry import landmark_to_pixel

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["RisingFlameState", "RisingFlamePower"]


class RisingFlameState(StrEnum):
    """Lifecycle states for the Rising Flame ability."""

    IDLE = "IDLE"
    STRIKING = "STRIKING"
    RECOVER = "RECOVER"


QUALITY_PRESETS = {
    "performance": {
        "max_segments": 15,
        "particle_rate": 5,
    },
    "balanced": {
        "max_segments": 30,
        "particle_rate": 15,
    },
    "cinematic": {
        "max_segments": 60,
        "particle_rate": 30,
    },
}


class RisingFlamePower(BasePower):
    """Rapid upward vertical slash that releases an orange fire slash and screen swing."""

    name = "rising_flame"
    display_name = "Rising Flame"
    version = "1.0.0"
    min_api = 1
    needs_hands = True
    needs_pose = False

    def __init__(self) -> None:
        """Create an inactive rising flame power."""
        super().__init__()
        self.state = RisingFlameState.IDLE
        self._age = 0.0
        self._num_points = 0
        self._head_idx = 0
        self._striking_hand: str | None = None
        self._prev_wrist_y: dict[str, float | None] = {"Left": None, "Right": None}
        self._max_trail_length = 0
        self._particle_rate = 0
        self._trail_points = np.zeros((1, 2), dtype=np.float32)

    def setup(self, ctx: PowerContext) -> None:
        """Configure preset settings and preallocate arrays."""
        super().setup(ctx)

        # Get quality preset from the global configuration if available
        preset_name = "cinematic"
        if self.ctx is not None and self.ctx.config is not None:
            preset_name = self.ctx.config.get("effects.preset", "cinematic")

        preset = QUALITY_PRESETS.get(preset_name, QUALITY_PRESETS["cinematic"])
        self._max_trail_length = self._config("max_segments", preset["max_segments"])
        self._particle_rate = self._config("particle_rate", preset["particle_rate"])

        # Preallocate NumPy point buffers to comply with memory stability rules
        self._trail_points = np.zeros((self._max_trail_length, 2), dtype=np.float32)
        self._reset()

    def teardown(self) -> None:
        """Clear all active visual states on deactivation."""
        self._reset()
        super().teardown()

    def _reset(self) -> None:
        self.state = RisingFlameState.IDLE
        self._age = 0.0
        self._num_points = 0
        self._head_idx = 0
        self._striking_hand = None
        self._prev_wrist_y = {"Left": None, "Right": None}

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance time-driven physics, gesture checking, and particle spawns."""
        del pose
        step = max(0.0, dt)
        self._age += step

        # First, track currently detected hands for quick lookup
        current_detected_hands = {
            hand.handedness: hand for hand in hands if hand.detected
        }

        # Calculate wrist velocities and check for gesture trigger in IDLE
        for hand in hands:
            if hand.detected and len(hand.landmarks) > 0:
                handedness = hand.handedness
                y = hand.landmarks[0].y
                prev_y = self._prev_wrist_y.get(handedness)

                if prev_y is not None and step > 0.0:
                    vy = (prev_y - y) / step
                else:
                    vy = 0.0

                # Check for upward slash gesture in IDLE
                if self.state == RisingFlameState.IDLE:
                    speed_thresh = float(self._config("speed_threshold", 2.5))
                    if vy > speed_thresh:
                        self.state = RisingFlameState.STRIKING
                        self._age = 0.0
                        self._striking_hand = handedness
                        self._num_points = 1
                        self._head_idx = 0
                        # Convert wrist landmark to pixel coordinates
                        if self.ctx:
                            w_pix = landmark_to_pixel(hand.landmarks[0], *self.ctx.frame_size)
                            self._trail_points[0] = w_pix
                        return

                self._prev_wrist_y[handedness] = y

        # Reset wrist trackers for hands that disappeared to prevent velocity spikes
        for h_type in list(self._prev_wrist_y.keys()):
            if h_type not in current_detected_hands:
                self._prev_wrist_y[h_type] = None

        # Process active states
        if self.state == RisingFlameState.STRIKING:
            # Trace the striking hand's wrist
            hand = None
            if self._striking_hand:
                hand = current_detected_hands.get(self._striking_hand)
            if hand is not None and len(hand.landmarks) > 0 and self.ctx:
                w_pix = landmark_to_pixel(hand.landmarks[0], *self.ctx.frame_size)
                # Update trail buffer in-place (circular ring buffer)
                self._head_idx = (self._head_idx + 1) % self._max_trail_length
                self._trail_points[self._head_idx] = w_pix
                if self._num_points < self._max_trail_length:
                    self._num_points += 1

                # Emit orange/yellow fire particles at the current wrist position
                if self.ctx.particles:
                    px, py = w_pix
                    for _ in range(self._particle_rate):
                        jx = random.uniform(-10.0, 10.0)
                        jy = random.uniform(-10.0, 10.0)
                        vx = random.uniform(-60.0, 60.0)
                        vy = random.uniform(-150.0, -50.0)  # Ascending velocities (negative y)
                        life = random.uniform(0.3, 0.7)
                        color = random.choice(
                            [(0, 120, 255), (0, 200, 255)]  # BGR: Orange, Yellow
                        )
                        size = random.uniform(3.0, 7.0)
                        self.ctx.particles.spawn(
                            x=float(px + jx),
                            y=float(py + jy),
                            vx=vx,
                            vy=vy,
                            life=life,
                            color=color,
                            size=size,
                            fade=True,
                        )

            strike_dur = float(self._config("strike_duration", 0.4))
            if self._age >= strike_dur:
                self.state = RisingFlameState.RECOVER
                self._age = 0.0

        elif self.state == RisingFlameState.RECOVER:
            # Decay the trail (pop oldest point)
            if self._num_points > 0:
                self._num_points -= 1

            # Spawn a few fading embers near the last known trail head during recovery
            if (
                self._num_points > 0
                and self.ctx
                and self.ctx.particles
                and self._particle_rate > 0
            ):
                px, py = self._trail_points[self._head_idx]
                rec_rate = max(1, self._particle_rate // 4)
                for _ in range(rec_rate):
                    jx = random.uniform(-15.0, 15.0)
                    jy = random.uniform(-15.0, 15.0)
                    vx = random.uniform(-40.0, 40.0)
                    vy = random.uniform(-80.0, -20.0)
                    life = random.uniform(0.2, 0.5)
                    color = random.choice([(0, 120, 255), (0, 200, 255)])
                    size = random.uniform(2.0, 5.0)
                    self.ctx.particles.spawn(
                        x=float(px + jx),
                        y=float(py + jy),
                        vx=vx,
                        vy=vy,
                        life=life,
                        color=color,
                        size=size,
                        fade=True,
                    )

            rec_dur = float(self._config("recover_duration", 0.5))
            if self._age >= rec_dur:
                self._reset()

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render the fire slash and heat distortion into the overlay."""
        limit = self._num_points
        if limit < 2:
            return

        fire_color = self._config("fire_color", [0, 120, 255])
        yellow_color = self._config("yellow_color", [0, 200, 255])
        core_color = self._config("core_color", [255, 255, 255])
        base_thick = float(self._config("trail_thickness", 16.0))

        bgr_fire = tuple(int(c) for c in fire_color)
        bgr_yellow = tuple(int(c) for c in yellow_color)
        bgr_core = tuple(int(c) for c in core_color)

        for i in range(limit - 1):
            idx1 = (self._head_idx - (limit - 1 - i)) % self._max_trail_length
            idx2 = (self._head_idx - (limit - 1 - (i + 1))) % self._max_trail_length

            p1 = (int(self._trail_points[idx1, 0]), int(self._trail_points[idx1, 1]))
            p2 = (int(self._trail_points[idx2, 0]), int(self._trail_points[idx2, 1]))

            # Normalized position along the trail (0.0 = tail/oldest, 1.0 = head/newest)
            t = (i + 1) / limit
            visibility = 0.3 + 0.7 * t
            thick = max(1, int(base_thick * t))

            # 1. Heat distortion (very wide, wobbly, transparent gray)
            wobble_x = int(math.sin(self._age * 50.0 + i) * 5)
            wobble_y = int(math.cos(self._age * 50.0 + i) * 5)
            p1_wobble = (p1[0] + wobble_x, p1[1] + wobble_y)
            p2_wobble = (p2[0] + wobble_x, p2[1] + wobble_y)
            cv2.line(
                overlay_rgba,
                p1_wobble,
                p2_wobble,
                (128, 128, 128, int(28 * visibility)),
                int(thick * 3.5),
                cv2.LINE_AA,
            )

            # 2. Layer A: Backing glow (orange, semi-transparent)
            cv2.line(
                overlay_rgba,
                p1,
                p2,
                (*bgr_fire, int(145 * visibility)),
                int(thick * 2.0),
                cv2.LINE_AA,
            )

            # 3. Layer B: Main fire body (yellow, higher opacity)
            cv2.line(
                overlay_rgba,
                p1,
                p2,
                (*bgr_yellow, int(235 * visibility)),
                int(thick * 1.2),
                cv2.LINE_AA,
            )

            # 4. Layer C: Hot inner core (white, solid opacity)
            cv2.line(
                overlay_rgba,
                p1,
                p2,
                (*bgr_core, int(255 * visibility)),
                max(1, int(thick // 3)),
                cv2.LINE_AA,
            )

    def get_screen_offset(self) -> tuple[float, float]:
        """Return a dynamic vertical offset (swing) during STRIKING state."""
        if self.state != RisingFlameState.STRIKING:
            return 0.0, 0.0

        duration = float(self._config("strike_duration", 0.4))
        if duration <= 0.0:
            return 0.0, 0.0

        t = self._age
        if t >= duration:
            return 0.0, 0.0

        progress = t / duration
        amplitude = float(self._config("swing_amplitude", 20.0))
        frequency = float(self._config("swing_frequency", 35.0))

        # Damped sine oscillation for vertical swing
        swing = amplitude * math.sin(t * frequency) * (1.0 - progress)
        return 0.0, swing

    def cooldown_fraction(self) -> float:
        """Return recovery progress for HUD indicators."""
        if self.state == RisingFlameState.IDLE:
            return 1.0
        if self.state == RisingFlameState.STRIKING:
            return 0.0
        duration = max(self._config("recover_duration", 0.5), 1e-6)
        return min(1.0, self._age / duration)

    def status(self) -> dict[str, Any]:
        """Expose core state indicators."""
        return {
            "state": self.state.value,
            "trail_length": self._num_points,
        }

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Trigger a strike with populated vertical trail for testing and previewing."""
        del direction
        self.state = RisingFlameState.STRIKING
        self._age = 0.0
        self._striking_hand = "Left"
        self._num_points = min(40, self._max_trail_length)
        cx, cy = origin

        # Populate vertical trail tracing upwards
        for i in range(self._num_points):
            idx = (self._head_idx - (self._num_points - 1 - i)) % self._max_trail_length
            progress = i / max(1, self._num_points - 1)
            self._trail_points[idx, 0] = cx + math.sin(i * 0.34) * 42.0 * progress
            self._trail_points[idx, 1] = cy - i * 7.0
