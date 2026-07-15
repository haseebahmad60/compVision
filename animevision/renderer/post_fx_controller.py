"""Narrow typed post-processing controller for visual powers."""

from __future__ import annotations

import math

__all__ = ["PostFxController"]


class PostFxController:
    """Manages active post-processing envelopes (shake, zoom, flash, shockwaves) driven by dt."""

    def __init__(self) -> None:
        """Create an inactive FX controller with default state."""
        # Camera Shake (dt-driven)
        self.shake_amplitude = 0.0
        self.shake_frequency = 30.0
        self.shake_decay = 5.0
        self.shake_time = 0.0
        self.swing_offset = (0.0, 0.0)

        # Zoom (dt-driven)
        self.zoom_factor = 1.0
        self.zoom_target = 1.0
        self.zoom_speed = 5.0
        self.zoom_decay = 3.0

        # Screen Flash (dt-driven)
        self.flash_color = (255, 255, 255)
        self.flash_alpha = 0.0
        self.flash_decay = 4.0

        # Vignette
        self.vignette_intensity = 0.0
        self.vignette_color = (0, 0, 0)

        # Color Grading
        self.grading_preset = "none"
        self.contrast = 1.0
        self.saturation = 1.0
        self.brightness = 0.0

        # Shockwave / Distortion
        self.shockwave_center = (0.0, 0.0)
        self.shockwave_radius = 0.0
        self.shockwave_max_radius = 0.0
        self.shockwave_speed = 0.0
        self.shockwave_thickness = 40.0
        self.shockwave_refraction = 0.0

        # Trails / Afterimages
        self.trail_length = 0
        self.trail_decay = 0.8

        # Chromatic Separation
        self.chromatic_offset = 0

        # Quality Preset Settings
        self.preset = "balanced"

    def trigger_shake(self, amplitude: float, frequency: float = 35.0, decay: float = 6.0) -> None:
        """Activate a translation camera shake envelope."""
        self.shake_amplitude = max(self.shake_amplitude, amplitude)
        self.shake_frequency = frequency
        self.shake_decay = decay
        self.shake_time = 0.0

    def trigger_zoom(self, target: float, speed: float = 8.0, decay: float = 4.0) -> None:
        """Activate a camera zoom envelope."""
        self.zoom_target = target
        self.zoom_speed = speed
        self.zoom_decay = decay

    def trigger_flash(self, color: tuple[int, int, int], alpha: float, decay: float = 5.0) -> None:
        """Activate a full-screen color flash overlay."""
        self.flash_color = color
        self.flash_alpha = max(self.flash_alpha, alpha)
        self.flash_decay = decay

    def trigger_shockwave(
        self,
        center: tuple[float, float],
        max_radius: float = 350.0,
        speed: float = 800.0,
        thickness: float = 40.0,
        refraction: float = 12.0,
    ) -> None:
        """Activate an expanding shockwave ripple."""
        self.shockwave_center = center
        self.shockwave_radius = 0.0
        self.shockwave_max_radius = max_radius
        self.shockwave_speed = speed
        self.shockwave_thickness = thickness
        self.shockwave_refraction = refraction

    def set_vignette(self, intensity: float, color: tuple[int, int, int] = (0, 0, 0)) -> None:
        """Configure the screen vignette vignette."""
        self.vignette_intensity = intensity
        self.vignette_color = color

    def set_color_grading(
        self,
        preset: str = "none",
        contrast: float = 1.0,
        saturation: float = 1.0,
        brightness: float = 0.0,
    ) -> None:
        """Configure color grading parameters."""
        self.grading_preset = preset
        self.contrast = contrast
        self.saturation = saturation
        self.brightness = brightness

    def set_trails(self, length: int, decay: float = 0.75) -> None:
        """Configure afterimages trail length and decay factor."""
        self.trail_length = length
        self.trail_decay = decay

    def reset_transient(self) -> None:
        """Clear power-owned post effects without changing the quality preset."""
        self.shake_amplitude = 0.0
        self.shake_time = 0.0
        self.swing_offset = (0.0, 0.0)
        self.zoom_factor = 1.0
        self.zoom_target = 1.0
        self.flash_alpha = 0.0
        self.vignette_intensity = 0.0
        self.grading_preset = "none"
        self.contrast = 1.0
        self.saturation = 1.0
        self.brightness = 0.0
        self.shockwave_radius = 0.0
        self.shockwave_max_radius = 0.0
        self.shockwave_refraction = 0.0
        self.trail_length = 0
        self.chromatic_offset = 0

    def get_shake_offset(self) -> tuple[float, float]:
        """Compute the current translation offset from trigonometric oscillation."""
        if self.shake_amplitude <= 0.01:
            return 0.0, 0.0
        angle = self.shake_time * self.shake_frequency
        offset_x = math.sin(angle) * self.shake_amplitude
        offset_y = math.cos(angle * 0.9) * self.shake_amplitude
        return offset_x, offset_y

    def update(self, dt: float) -> None:
        """Advance all active post-processing envelopes by delta time.

        Args:
            dt: Frame delta time in seconds.
        """
        step = max(0.0, dt)

        # 1. Update shake
        if self.shake_amplitude > 0.0:
            self.shake_time += step
            self.shake_amplitude = max(0.0, self.shake_amplitude - step * self.shake_decay * self.shake_amplitude)
            if self.shake_amplitude <= 0.01:
                self.shake_amplitude = 0.0
                self.shake_time = 0.0

        # 2. Update zoom
        if self.zoom_factor < self.zoom_target:
            self.zoom_factor = min(self.zoom_target, self.zoom_factor + step * self.zoom_speed)
        elif self.zoom_factor > 1.0:
            self.zoom_factor = max(1.0, self.zoom_factor - step * self.zoom_decay)

        # 3. Update flash
        if self.flash_alpha > 0.0:
            self.flash_alpha = max(0.0, self.flash_alpha - step * self.flash_decay)

        # 4. Update shockwave
        if self.shockwave_radius < self.shockwave_max_radius:
            self.shockwave_radius += step * self.shockwave_speed
            if self.shockwave_radius >= self.shockwave_max_radius:
                self.shockwave_radius = self.shockwave_max_radius
                self.shockwave_refraction = 0.0
