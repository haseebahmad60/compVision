"""Elastic web string effect connecting anchor to hand."""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import TYPE_CHECKING

import cv2
import numpy as np

from animevision.renderer.effects.base_effect import BaseEffect

if TYPE_CHECKING:
    from animevision.renderer.particles import ParticleSystem

__all__ = ["ElasticWebEffect"]


class ElasticWebEffect(BaseEffect):
    """Draws an anchored web line back to the hand that jitters under tension."""

    def __init__(
        self,
        anchor_x: float,
        anchor_y: float,
        get_hand_pos_fn: Callable[[], tuple[float, float] | None],
        particle_system: ParticleSystem,
        strand_count: int = 3,
        thickness: int = 2,
    ) -> None:
        """Create the elastic web effect."""
        self.anchor_x = anchor_x
        self.anchor_y = anchor_y
        self._get_hand_pos = get_hand_pos_fn
        self._particles = particle_system
        self._strand_count = strand_count
        self._thickness = thickness

        self._done = False
        self._is_snapping = False
        self._snap_progress = 0.0
        self._tension_level = 0.0

        self._hand_pos: tuple[float, float] | None = None
        self._last_valid_hand_pos: tuple[float, float] | None = None
        self._time = 0.0

        # Generate a stable set of spokes for the sticky splat
        self._splat_spokes: list[tuple[float, float, int]] = []
        for _ in range(8):
            angle = random.uniform(0, 2 * math.pi)
            length = random.uniform(10.0, 22.0)
            self._splat_spokes.append((math.cos(angle), math.sin(angle), int(length)))
        self._strand_phases = [random.uniform(0.0, math.tau) for _ in range(max(1, strand_count))]

    def set_tension(self, level: float) -> None:
        """Set the tension level (0.0 = slack, 1.0 = highly strained)."""
        self._tension_level = np.clip(level, 0.0, 1.0)

    def snap(self) -> None:
        """Trigger a fast snap contraction back to the anchor point."""
        if not self._is_snapping:
            self._is_snapping = True
            self._snap_progress = 0.0

    def update(self, dt: float) -> None:
        """Update simulation states and spawn tension residue particles."""
        self._time += dt
        if self._is_snapping:
            self._snap_progress += dt * 5.0  # complete snap in 0.2 seconds
            if self._snap_progress >= 1.0:
                self._done = True
            return

        # Fetch current hand position
        pos = self._get_hand_pos()
        if pos is not None:
            self._hand_pos = pos
            self._last_valid_hand_pos = pos

        # Spawn strain particles if tension is high
        if self._tension_level > 0.5 and random.random() < 0.25 and pos is not None:
            # Pick a random point along the web line to spawn a strain dust particle
            t = random.uniform(0.1, 0.9)
            px = self.anchor_x + (pos[0] - self.anchor_x) * t
            py = self.anchor_y + (pos[1] - self.anchor_y) * t

            self._particles.spawn(
                x=px,
                y=py,
                vx=random.uniform(-20, 20),
                vy=random.uniform(-20, 20),
                life=random.uniform(0.15, 0.4),
                color=(240, 240, 240),
                size=random.uniform(1.5, 3.5),
                fade=True,
            )

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render the anchor splat and the elastic line (jittered if high tension)."""
        h, w = overlay_rgba.shape[:2]
        shimmer = 0.85 + 0.15 * math.sin(self._time * 25.0)
        fade = 1.0 - self._snap_progress if self._is_snapping else 1.0
        alpha_mult = shimmer * fade

        # Draw anchor splat (outer circle + inner core + radial spokes)
        ax, ay = int(self.anchor_x), int(self.anchor_y)
        if 0 <= ax < w and 0 <= ay < h:
            cv2.circle(
                overlay_rgba, (ax, ay), 10, (255, 255, 255, int(150 * alpha_mult)), -1, cv2.LINE_AA
            )
            cv2.circle(
                overlay_rgba, (ax, ay), 6, (220, 220, 220, int(255 * alpha_mult)), -1, cv2.LINE_AA
            )

            # Draw splat spokes
            for cos_a, sin_a, length in self._splat_spokes:
                ex = int(self.anchor_x + cos_a * length)
                ey = int(self.anchor_y + sin_a * length)
                cv2.line(
                    overlay_rgba,
                    (ax, ay),
                    (ex, ey),
                    (255, 255, 255, int(180 * alpha_mult)),
                    2,
                    cv2.LINE_AA,
                )
                cv2.circle(
                    overlay_rgba,
                    (ex, ey),
                    3,
                    (255, 255, 255, int(220 * alpha_mult)),
                    -1,
                    cv2.LINE_AA,
                )

        # Get target endpoint
        target: tuple[float, float] | None = None
        if self._is_snapping:
            if self._last_valid_hand_pos:
                t = self._snap_progress
                tx = (
                    self._last_valid_hand_pos[0]
                    + (self.anchor_x - self._last_valid_hand_pos[0]) * t
                )
                ty = (
                    self._last_valid_hand_pos[1]
                    + (self.anchor_y - self._last_valid_hand_pos[1]) * t
                )
                target = (tx, ty)
        else:
            target = self._hand_pos

        if target is None:
            return

        dx = target[0] - self.anchor_x
        dy = target[1] - self.anchor_y
        dist = math.hypot(dx, dy)
        if dist < 2.0:
            return

        nx = -dy / dist
        ny = dx / dist

        # A restrained cyan underglow separates the white web from bright backgrounds.
        glow_alpha = int((55 + self._tension_level * 45) * alpha_mult)
        cv2.line(
            overlay_rgba,
            (int(self.anchor_x), int(self.anchor_y)),
            (int(target[0]), int(target[1])),
            (100, 205, 255, glow_alpha),
            self._thickness + 7,
            cv2.LINE_AA,
        )

        # Draw multiple strands
        num_steps = 15
        for s in range(self._strand_count):
            # Calculate noise/jitter amplitude for this strand
            if s == 0:
                # Main strand
                max_amp = 1.0 + self._tension_level * 2.0
            else:
                # Auxiliary fuzzy strands
                max_amp = 3.0 + s * 2.0 + self._tension_level * 5.0

            # Time-varying phase per strand to make them animate/shimmer independently
            phase = self._time * 15.0 + s * 2.0

            # Generate points along the line
            pts = []
            for j in range(num_steps + 1):
                t = j / num_steps
                bx = self.anchor_x + dx * t
                by = self.anchor_y + dy * t
                envelope = t * (1.0 - t) * 4.0  # zero at ends, max at middle

                secondary_phase = self._strand_phases[s % len(self._strand_phases)]
                jitter = (
                    math.sin(t * math.pi * 2.0 + phase) * max_amp
                    + math.sin(t * math.pi * 5.0 + secondary_phase + self._time * 8.0)
                    * max_amp
                    * 0.35
                ) * envelope
                px = bx + nx * jitter
                py = by + ny * jitter
                pts.append((px, py))

            # Draw segments with tapering thickness (thicker at hand/target, thinner at anchor)
            for j in range(num_steps):
                p1 = pts[j]
                p2 = pts[j + 1]
                t_mid = (j + 0.5) / num_steps

                # Taper: thickness is higher near target (t_mid -> 1)
                if s == 0:
                    thickness = max(1, int(t_mid * self._thickness))
                    color = (255, 255, 255, int(255 * alpha_mult))
                else:
                    thickness = 1
                    color = (240, 240, 240, int(150 * alpha_mult))

                cv2.line(
                    overlay_rgba,
                    (int(p1[0]), int(p1[1])),
                    (int(p2[0]), int(p2[1])),
                    color,
                    thickness,
                    cv2.LINE_AA,
                )

        # Transverse silk bridges turn the bundle into recognizable webbing.
        bridge_count = max(4, min(12, int(dist / 58.0)))
        for bridge in range(1, bridge_count):
            t = bridge / bridge_count
            envelope = math.sin(t * math.pi)
            center_x = self.anchor_x + dx * t
            center_y = self.anchor_y + dy * t
            wave = math.sin(t * math.tau * 2.0 + self._time * 10.0) * 2.0 * envelope
            half_span = (5.0 + self._strand_count * 1.7) * envelope
            p1 = (
                int(center_x + nx * (wave - half_span)),
                int(center_y + ny * (wave - half_span)),
            )
            p2 = (
                int(center_x + nx * (wave + half_span)),
                int(center_y + ny * (wave + half_span)),
            )
            bridge_alpha = int((125 + self._tension_level * 85) * alpha_mult)
            cv2.line(
                overlay_rgba,
                p1,
                p2,
                (245, 252, 255, bridge_alpha),
                1,
                cv2.LINE_AA,
            )

    def finished(self) -> bool:
        """Return True when the snap animation completes."""
        return self._done
