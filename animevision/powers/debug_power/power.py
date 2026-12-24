"""Placeholder debug power to verify framework integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

import cv2
import numpy as np

from animevision.powers.base_power import BasePower

if TYPE_CHECKING:
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["DebugPower"]


class DebugPower(BasePower):
    """Placeholder power drawing a solid green indicator at screen center."""

    name = "debug_power"
    display_name = "Debug Placeholder"
    version = "1.0.0"
    min_api = 1

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Idle update."""
        pass

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """No-op debug fire."""
        pass

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Draw a center green dot and tracking details if hands are detected."""
        if self.ctx is None:
            return
        width, height = self.ctx.frame_size
        cx, cy = width // 2, height // 2

        # Draw a bright green circle at screen center (BGRA format)
        cv2.circle(overlay_rgba, (cx, cy), 15, (0, 255, 0, 255), -1, cv2.LINE_AA)

        # Draw small indicator text
        cv2.putText(
            overlay_rgba,
            "[Debug Power Active]",
            (cx - 80, cy + 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 255, 0, 255),
            1,
            cv2.LINE_AA,
        )
