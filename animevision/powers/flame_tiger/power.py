"""Flame Tiger visual power state machine with zero-allocation procedural ribbons."""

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

__all__ = ["FlameTigerPower", "FlameState"]

class FlameState(StrEnum):
    """Flame Tiger animation states."""
    IDLE = "idle"
    CHARGING = "charging"
    STRIKING = "striking"
    RECOVER = "recover"

# Stylized tiger face silhouette polygon centered at (0, 0)
TIGER_FACE_PROTOTYPE = np.array([
    [0.0, -1.0],   # Forehead top center
    [0.2, -0.7],   # Right forehead
    [0.5, -0.9],   # Right ear outer tip
    [0.4, -0.4],   # Right ear inner base
    [0.8, -0.2],   # Right cheek upper
    [0.9, 0.2],    # Right cheek tip
    [0.5, 0.4],    # Right cheek lower
    [0.4, 0.8],    # Right chin
    [0.0, 1.0],    # Chin bottom center
    [-0.4, 0.8],   # Left chin
    [-0.5, 0.4],   # Left cheek lower
    [-0.9, 0.2],   # Left cheek tip
    [-0.8, -0.2],  # Left cheek upper
    [-0.4, -0.4],  # Left ear inner base
    [-0.5, -0.9],  # Left ear outer tip
    [-0.2, -0.7],  # Left forehead
], dtype=np.float32)

PRESETS = {
    "performance": {
        "ribbons": 1,
        "segments": 10,
        "particle_rate": 10.0,
    },
    "balanced": {
        "ribbons": 3,
        "segments": 20,
        "particle_rate": 30.0,
    },
    "cinematic": {
        "ribbons": 3,
        "segments": 40,
        "particle_rate": 80.0,
    },
}

class FlameTigerPower(BasePower):
    """Cross wrists to charge, slash out rapidly to launch the Flame Tiger ribbons and face."""

    name = "flame_tiger"
    display_name = "Flame Tiger"
    version = "1.0.0"
    needs_hands = False
    needs_pose = True

    def __init__(self) -> None:
        """Create the Flame Tiger power and preallocate drawing buffers."""
        super().__init__()
        self.state = FlameState.IDLE
        self._age = 0.0
        self._prev_dist = None
        self._lost_tracking_time = 0.0
        self._cooldown_remaining = 0.0
        self._particle_budget = 0.0

        # Preallocated buffers for zero-allocation rendering
        # Up to 3 ribbons, up to 40 segments each, shape: (3, 40, 1, 2)
        self._ribbon_points = np.zeros((3, 40, 1, 2), dtype=np.int32)
        # Preallocated buffer for tiger face: shape (len(TIGER_FACE_PROTOTYPE), 1, 2)
        self._tiger_face_buffer = np.zeros((len(TIGER_FACE_PROTOTYPE), 1, 2), dtype=np.int32)

        # Preallocated lists of buffers/views for cv2 calls (to avoid list allocation in draw)
        self._tiger_face_poly_list = [self._tiger_face_buffer]

        # Strike state cache
        self._strike_origin = (0, 0)
        self._ribbon_dirs = [(1.0, 0.0), (1.0, 0.0), (1.0, 0.0)]

        # Preset properties
        self._current_preset = None
        self._num_ribbons = 3
        self._num_segments = 20
        self._particle_rate = 30.0
        self._active_ribbon_views = []
        self._active_ribbon_poly_lists = []

    def setup(self, ctx: PowerContext) -> None:
        """Called when power starts. Set up preset and reset states."""
        super().setup(ctx)
        self._reset()

        # Apply initial preset
        preset = self.ctx.post_fx.preset if (self.ctx and self.ctx.post_fx) else "balanced"
        self._apply_preset(preset)

    def teardown(self) -> None:
        """Deactivate the power."""
        self._reset()
        super().teardown()

    def _apply_preset(self, preset: str) -> None:
        if preset not in PRESETS:
            preset = "balanced"
        self._current_preset = preset
        cfg = PRESETS[preset]
        self._num_ribbons = cfg["ribbons"]
        self._num_segments = cfg["segments"]
        self._particle_rate = cfg["particle_rate"]

        # Slices from preallocated array
        self._active_ribbon_views = [
            self._ribbon_points[i, :self._num_segments] for i in range(self._num_ribbons)
        ]
        # Pre-wrap each sliced view in a list so we can pass it directly to cv2.polylines
        self._active_ribbon_poly_lists = [[view] for view in self._active_ribbon_views]

    def _reset(self) -> None:
        self.state = FlameState.IDLE
        self._age = 0.0
        self._prev_dist = None
        self._lost_tracking_time = 0.0
        self._particle_budget = 0.0

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Advance gesture tracking and timers."""
        del hands
        step = max(0.0, dt)
        self._age += step

        # Sync/update preset if it changed
        preset = self.ctx.post_fx.preset if (self.ctx and self.ctx.post_fx) else "balanced"
        if preset != self._current_preset:
            self._apply_preset(preset)

        if self._cooldown_remaining > 0.0:
            self._cooldown_remaining = max(0.0, self._cooldown_remaining - step)

        pose_detected = pose is not None and pose.detected and len(pose.landmarks) > 16
        if pose_detected:
            lm15 = pose.landmarks[15]
            lm16 = pose.landmarks[16]
            dist = math.sqrt(
                (lm15.x - lm16.x) ** 2 +
                (lm15.y - lm16.y) ** 2 +
                (lm15.z - lm16.z) ** 2
            )
            if self._prev_dist is not None and step > 0.0:
                speed = (dist - self._prev_dist) / step
            else:
                speed = 0.0
            self._prev_dist = dist
        else:
            dist = 999.0
            speed = 0.0
            self._prev_dist = None

        # IDLE
        if self.state is FlameState.IDLE:
            if pose_detected and dist < 0.16 and self._cooldown_remaining <= 0.0:
                self.state = FlameState.CHARGING
                self._age = 0.0
                self._lost_tracking_time = 0.0
            return

        # CHARGING
        if self.state is FlameState.CHARGING:
            if pose_detected:
                self._lost_tracking_time = 0.0
                if speed > 2.0:
                    self._fire_strike(pose)
                    return
                # Slow uncrossing reset
                if dist > 0.40:
                    self._reset()
                    return
            else:
                self._lost_tracking_time += step
                if self._lost_tracking_time > 0.15:
                    self._reset()
                    return

            if self._age > 2.0:  # 2.0s charge timeout
                self._reset()
            return

        # STRIKING
        if self.state is FlameState.STRIKING:
            self._emit_particles(step)
            # Strike duration: 0.8s
            if self._age >= 0.8:
                self.state = FlameState.RECOVER
                self._age = 0.0
            return

        # RECOVER
        if self.state is FlameState.RECOVER:
            # Recover duration: 0.4s
            if self._age >= 0.4:
                self._reset()
            return

    def _fire_strike(self, pose: PoseResult) -> None:
        self.state = FlameState.STRIKING
        self._age = 0.0
        self._cooldown_remaining = 1.2

        # Wrist position at the moment of slash
        lm15 = pose.landmarks[15]
        lm16 = pose.landmarks[16]

        # Midpoint in pixel space
        frame_size = self.ctx.frame_size if self.ctx else (1280, 720)
        p15 = landmark_to_pixel(lm15, *frame_size)
        p16 = landmark_to_pixel(lm16, *frame_size)
        self._strike_origin = ((p15[0] + p16[0]) // 2, (p15[1] + p16[1]) // 2)

        # Ribbon direction vector
        dx = lm16.x - lm15.x
        dy = lm16.y - lm15.y
        length = math.hypot(dx, dy)
        if length > 0.01:
            dir_x, dir_y = dx / length, dy / length
        else:
            dir_x, dir_y = 1.0, 0.0

        # Central ribbon (r=0)
        self._ribbon_dirs[0] = (dir_x, dir_y)
        # Side ribbons (r=1, r=2) rotated by +30 and -30 degrees
        cos_p = math.cos(math.pi / 6.0)
        sin_p = math.sin(math.pi / 6.0)
        self._ribbon_dirs[1] = (dir_x * cos_p - dir_y * sin_p, dir_x * sin_p + dir_y * cos_p)

        cos_m = math.cos(-math.pi / 6.0)
        sin_m = math.sin(-math.pi / 6.0)
        self._ribbon_dirs[2] = (dir_x * cos_m - dir_y * sin_m, dir_x * sin_m + dir_y * cos_m)

        # Trigger screen post effects
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            p_fx.trigger_shake(amplitude=15.0)
            p_fx.trigger_zoom(target=1.10)
            p_fx.trigger_flash(color=(0, 69, 255), alpha=0.8)  # Orange-red flash BGR
            p_fx.trigger_shockwave(center=(float(self._strike_origin[0]), float(self._strike_origin[1])))

        # Play strike sound
        if self.ctx and self.ctx.audio:
            if hasattr(self.ctx.audio, "play"):
                self.ctx.audio.play("web_fire")

    def _emit_particles(self, dt: float) -> None:
        if self.ctx is None:
            return
        self._particle_budget += dt * self._particle_rate
        count = min(int(self._particle_budget), 10)
        self._particle_budget -= count

        # Ribbon properties to spawn along
        current_length = min(600.0, 1200.0 * self._age)

        # Colors BGR
        ember_colors = [(0, 69, 255), (0, 0, 255), (0, 255, 255)]  # Orange, Red, Yellow
        smoke_colors = [(128, 128, 128), (220, 220, 220)]  # Grey, White

        for _ in range(count):
            # Pick a ribbon
            r = random.randint(0, self._num_ribbons - 1)
            dir_x, dir_y = self._ribbon_dirs[r]

            # Spawn either at tiger head (leading tip) or along the ribbon
            is_head = random.random() < 0.4
            if is_head:
                px = self._strike_origin[0] + dir_x * current_length
                py = self._strike_origin[1] + dir_y * current_length
            else:
                # Along the body
                t = random.random()
                px = self._strike_origin[0] + dir_x * current_length * t
                py = self._strike_origin[1] + dir_y * current_length * t

            # Add undulation offset to spawn exactly on the undulating ribbon
            idx = int(t * (self._num_segments - 1)) if not is_head else (self._num_segments - 1)
            offset = 25.0 * math.sin(20.0 * self._age - 0.4 * idx + r * 1.5)
            perp_x, perp_y = -dir_y, dir_x
            px += perp_x * offset
            py += perp_y * offset

            # Spawn ember or smoke
            is_ember = random.random() < 0.7
            if is_ember:
                color = random.choice(ember_colors)
                # Spray backwards & outwards
                vx = -dir_x * random.uniform(100.0, 300.0) + random.uniform(-40.0, 40.0)
                vy = -dir_y * random.uniform(100.0, 300.0) + random.uniform(-40.0, 40.0)
                life = random.uniform(0.3, 0.7)
                size = random.uniform(3.0, 6.0)
            else:
                color = random.choice(smoke_colors)
                # Drifting smoke
                vx = -dir_x * random.uniform(50.0, 150.0) + random.uniform(-20.0, 20.0)
                vy = -dir_y * random.uniform(50.0, 150.0) - random.uniform(10.0, 35.0)
                life = random.uniform(0.6, 1.2)
                size = random.uniform(5.0, 10.0)

            self.ctx.particles.spawn(
                x=float(px),
                y=float(py),
                vx=float(vx),
                vy=float(vy),
                life=life,
                color=color,
                size=size,
                fade=True
            )

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw ribbons and tiger face onto overlay_rgba."""
        if self.state is not FlameState.STRIKING:
            return

        # Advance geometry in-place
        current_length = min(600.0, 1200.0 * self._age)
        amplitude = 25.0

        for r in range(self._num_ribbons):
            dir_x, dir_y = self._ribbon_dirs[r]
            perp_x, perp_y = -dir_y, dir_x
            view = self._active_ribbon_views[r]

            for i in range(self._num_segments):
                dist_i = current_length * (i / max(1, self._num_segments - 1))
                offset = amplitude * math.sin(20.0 * self._age - 0.4 * i + r * 1.5)
                # Apply taper at the start/end to make it smooth
                taper = math.sin(math.pi * i / max(1, self._num_segments - 1))
                offset *= taper

                px = self._strike_origin[0] + dir_x * dist_i + perp_x * offset
                py = self._strike_origin[1] + dir_y * dist_i + perp_y * offset
                view[i, 0, 0] = int(px)
                view[i, 0, 1] = int(py)

        # Draw the undulating flame ribbons
        orange_color = (0, 69, 255) # BGR
        red_color = (0, 0, 255)
        yellow_color = (0, 255, 255)
        white_color = (255, 255, 255)

        for r in range(self._num_ribbons):
            poly_list = self._active_ribbon_poly_lists[r]
            # Outer Red Glow
            cv2.polylines(overlay_rgba, poly_list, False, (*red_color, 80), 22, cv2.LINE_AA)
            # Main Orange Ribbon
            cv2.polylines(overlay_rgba, poly_list, False, (*orange_color, 180), 12, cv2.LINE_AA)
            # Yellow Core
            cv2.polylines(overlay_rgba, poly_list, False, (*yellow_color, 240), 6, cv2.LINE_AA)
            # White Core
            cv2.polylines(overlay_rgba, poly_list, False, (*white_color, 255), 2, cv2.LINE_AA)

        # Central ribbon (r=0) leading tip for tiger face
        central_view = self._active_ribbon_views[0]
        tx = central_view[-1, 0, 0]
        ty = central_view[-1, 0, 1]

        # Rotate to match ribbon direction
        dir_x, dir_y = self._ribbon_dirs[0]
        theta = math.atan2(dir_y, dir_x)
        cos_t = math.cos(theta)
        sin_t = math.sin(theta)
        scale = 55.0

        for j in range(len(TIGER_FACE_PROTOTYPE)):
            px = TIGER_FACE_PROTOTYPE[j, 0] * scale
            py = TIGER_FACE_PROTOTYPE[j, 1] * scale
            rx = px * cos_t - py * sin_t
            ry = px * sin_t + py * cos_t
            self._tiger_face_buffer[j, 0, 0] = int(rx + tx)
            self._tiger_face_buffer[j, 0, 1] = int(ry + ty)

        # Draw Tiger face: Solid Orange fill, and yellow outline
        cv2.fillPoly(overlay_rgba, self._tiger_face_poly_list, (*orange_color, 210))
        cv2.polylines(overlay_rgba, self._tiger_face_poly_list, True, (*yellow_color, 255), 3, cv2.LINE_AA)

    def get_screen_offset(self) -> tuple[float, float]:
        """Camera shake offset during striking phase."""
        if self.state is not FlameState.STRIKING:
            return 0.0, 0.0
        # Decay shake over the 0.8s strike duration
        decay = max(0.0, 1.0 - self._age / 0.8)
        amplitude = 15.0 * decay
        return math.sin(self._age * 55.0) * amplitude, math.cos(self._age * 45.0) * amplitude

    def status(self) -> dict[str, Any]:
        """HUD status values."""
        return {
            "state": self.state.value,
            "preset": self._current_preset or "none",
        }

    def cooldown_fraction(self) -> float:
        """Return the fraction of cooldown completed (1.0 = fully cooled down/ready)."""
        if self.state is FlameState.STRIKING:
            return 0.0
        if self.state is FlameState.RECOVER:
            return min(1.0, self._age / 0.4)
        if self._cooldown_remaining > 0.0:
            return 1.0 - (self._cooldown_remaining / 1.2)
        return 1.0

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Force strike immediately for debugging, benchmarks, and previews."""
        self.state = FlameState.STRIKING
        self._age = 0.0
        self._strike_origin = origin

        dx, dy = direction
        length = math.hypot(dx, dy)
        if length > 0.01:
            dir_x, dir_y = dx / length, dy / length
        else:
            dir_x, dir_y = 1.0, 0.0

        # Central ribbon (r=0)
        self._ribbon_dirs[0] = (dir_x, dir_y)
        # Side ribbons (r=1, r=2) rotated by +30 and -30 degrees
        cos_p = math.cos(math.pi / 6.0)
        sin_p = math.sin(math.pi / 6.0)
        self._ribbon_dirs[1] = (dir_x * cos_p - dir_y * sin_p, dir_x * sin_p + dir_y * cos_p)

        cos_m = math.cos(-math.pi / 6.0)
        sin_m = math.sin(-math.pi / 6.0)
        self._ribbon_dirs[2] = (dir_x * cos_m - dir_y * sin_m, dir_x * sin_m + dir_y * cos_m)

        # Trigger screen post effects
        if self.ctx and self.ctx.post_fx:
            p_fx = self.ctx.post_fx
            p_fx.trigger_shake(amplitude=15.0)
            p_fx.trigger_zoom(target=1.10)
            p_fx.trigger_flash(color=(0, 69, 255), alpha=0.8)  # Orange-red flash BGR
            p_fx.trigger_shockwave(center=(float(self._strike_origin[0]), float(self._strike_origin[1])))
