"""Layered visual rendering for the Kamehameha plugin."""

from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np

from animevision.renderer.effects.beams import draw_energy_beam
from animevision.renderer.effects.glows import radial_glow
from animevision.utils.easing import ease_in_out_cubic, ease_out_cubic

__all__ = ["CONFIG_KEYS", "KamehamehaVisuals"]

CONFIG_KEYS = (
    "charge_duration",
    "charge_start_distance",
    "charge_release_distance",
    "hand_lost_grace",
    "fire_duration",
    "recover_duration",
    "beam_length",
    "beam_width",
    "beam_initial_intensity",
    "aura_radius",
    "orb_radius",
    "ring_count",
    "arc_count",
    "particle_rate",
    "particle_lifetime",
    "particle_speed",
    "particle_size",
    "screen_shake",
    "charge_color",
    "beam_color",
    "sound_volume",
)


class KamehamehaVisuals:
    """Render charge, beam, and recovery layers from immutable plugin settings."""

    def __init__(self, settings: dict[str, Any]) -> None:
        """Keep a reference to the setup-time configuration snapshot."""
        self._settings = settings

    def draw_charge(
        self,
        overlay: np.ndarray,
        palms: tuple[tuple[int, int], tuple[int, int]],
        charge: float,
        age: float,
    ) -> None:
        """Draw converging palm auras and orbiting elliptical energy rings."""
        left, right = palms
        center = ((left[0] + right[0]) // 2, (left[1] + right[1]) // 2)
        eased = ease_in_out_cubic(charge)
        color = self.color("charge_color")
        aura = max(1, int(self.number("aura_radius") * (0.35 + 0.65 * eased)))
        orb = max(1, int(self.number("orb_radius") * (0.25 + 0.75 * eased)))
        radial_glow(overlay, left, aura // 2, color, 0.55 + 0.35 * eased)
        radial_glow(overlay, right, aura // 2, color, 0.55 + 0.35 * eased)
        radial_glow(overlay, center, orb, color, 0.75 + 0.25 * eased)
        phase = age * 4.6
        ring_count = max(1, int(self.number("ring_count")))
        for index in range(ring_count):
            fraction = (index + 1) / ring_count
            radius = int(aura * fraction * (0.82 + 0.12 * math.sin(phase + index)))
            cv2.ellipse(
                overlay,
                center,
                (max(1, radius), max(1, radius // 3)),
                math.degrees(phase) + index * 37.0,
                0,
                290,
                (*color, int(80 + 120 * eased)),
                2,
                cv2.LINE_AA,
            )
        cv2.line(overlay, left, right, (*color, int(100 + 130 * eased)), 2, cv2.LINE_AA)

    def draw_beam(
        self,
        overlay: np.ndarray,
        origin: tuple[int, int],
        direction: tuple[float, float],
        age: float,
    ) -> None:
        """Draw the beam body, white-hot core, glow, and animated edge arcs."""
        progress = min(1.0, age / max(self.number("fire_duration"), 1e-6))
        initial = self.number("beam_initial_intensity")
        attack = ease_out_cubic(min(1.0, progress * 5.0))
        envelope = (initial + (1.0 - initial) * attack) * (1.0 - progress**3)
        length = self.number("beam_length")
        end = (
            int(origin[0] + direction[0] * length),
            int(origin[1] + direction[1] * length),
        )
        width = max(2, int(self.number("beam_width") * (0.55 + envelope)))
        color = self.color("beam_color")
        radial_glow(overlay, origin, width * 4, color, envelope)
        draw_energy_beam(overlay, origin, end, width, color, envelope)
        normal = (-direction[1], direction[0])
        for index in range(int(self.number("arc_count"))):
            offset = math.sin(age * 26.0 + index * 1.7) * width * 1.8
            start = (int(origin[0] + normal[0] * offset), int(origin[1] + normal[1] * offset))
            arc_end = (
                int(end[0] + normal[0] * offset * 0.25),
                int(end[1] + normal[1] * offset * 0.25),
            )
            cv2.line(overlay, start, arc_end, (*color, int(55 * envelope)), 1, cv2.LINE_AA)

    def draw_recovery(self, overlay: np.ndarray, origin: tuple[int, int], age: float) -> None:
        """Draw a shrinking residual glow after the beam ends."""
        duration = max(self.number("recover_duration"), 1e-6)
        fade = max(0.0, 1.0 - age / duration)
        radial_glow(
            overlay,
            origin,
            max(1, int(self.number("orb_radius") * fade)),
            self.color("charge_color"),
            fade,
        )

    def number(self, name: str) -> float:
        """Return a numeric visual setting."""
        value = self._settings.get(name, 0.0)
        return float(value) if isinstance(value, int | float) else 0.0

    def color(self, name: str) -> tuple[int, int, int]:
        """Return a clamped BGR visual setting."""
        value = self._settings.get(name, [255, 255, 255])
        if isinstance(value, list) and len(value) == 3:
            return tuple(int(max(0, min(255, channel))) for channel in value)
        return 255, 255, 255
