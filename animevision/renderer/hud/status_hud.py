"""Compact live status HUD for AnimeVision."""

from __future__ import annotations

import numpy as np

from animevision.core.performance_monitor import PerformanceMonitor

__all__ = ["StatusHud"]

_ACCENT = (255, 210, 90)
_WHITE = (255, 255, 255)
_SHADOW = (0, 0, 0)
_GREEN = (80, 220, 100)


class StatusHud:
    """Draw a readable system and active-power panel."""

    def __init__(self, perf: PerformanceMonitor) -> None:
        """Create the HUD using a shared performance monitor."""
        self._perf = perf

    def draw(
        self,
        frame: np.ndarray,
        active_power: str | None = None,
        cooldown_frac: float | None = None,
        *,
        recording: bool = False,
        gif_capturing: bool = False,
        notice: str = "",
    ) -> None:
        """Render the HUD onto a BGR frame."""
        import cv2

        _, width = frame.shape[:2]
        fps = self._perf.fps()
        fps_color = _GREEN if fps >= 28.0 else (80, 170, 255)
        left, top = 12, 12
        panel_width = min(340, max(230, width - 24))
        panel_height = 70

        cv2.rectangle(
            frame, (left, top), (left + panel_width, top + panel_height), (12, 18, 24), -1
        )
        cv2.rectangle(
            frame,
            (left, top),
            (left + panel_width, top + panel_height),
            _ACCENT,
            1,
            cv2.LINE_AA,
        )
        cv2.rectangle(frame, (left, top), (left + 4, top + panel_height), _ACCENT, -1)

        self._put(frame, "ANIMEVISION", (left + 16, top + 22), 0.42, _ACCENT, 1)
        self._put(
            frame,
            f"{fps:04.1f} FPS",
            (left + panel_width - 92, top + 22),
            0.48,
            fps_color,
            1,
        )

        power_label = (
            active_power.replace("_", " ").upper()
            if active_power and active_power != "none"
            else "NO POWER"
        )
        self._put(frame, power_label, (left + 16, top + 49), 0.58, _WHITE)
        self._put(
            frame,
            "ESC QUIT  D VISION",
            (left + panel_width - 140, top + 48),
            0.32,
            (175, 195, 205),
            1,
        )
        if cooldown_frac is not None:
            self._draw_cooldown(frame, width, top + panel_height + 8, cooldown_frac)
        self._draw_capture_state(frame, width, recording, gif_capturing)
        if notice:
            self._draw_notice(frame, notice)

    @classmethod
    def _draw_capture_state(
        cls,
        frame: np.ndarray,
        width: int,
        recording: bool,
        gif_capturing: bool,
    ) -> None:
        import cv2

        y = 28
        if recording:
            cv2.circle(frame, (width - 82, y - 5), 6, (35, 45, 245), -1, cv2.LINE_AA)
            cls._put(frame, "REC", (width - 66, y), 0.46, (90, 110, 255), 2)
            y += 26
        if gif_capturing:
            cv2.circle(frame, (width - 82, y - 5), 6, (40, 205, 255), -1, cv2.LINE_AA)
            cls._put(frame, "GIF", (width - 66, y), 0.46, (80, 225, 255), 2)

    @classmethod
    def _draw_notice(cls, frame: np.ndarray, notice: str) -> None:
        import cv2

        height, width = frame.shape[:2]
        (text_width, _), _ = cv2.getTextSize(notice, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
        panel_width = min(width - 24, text_width + 34)
        x = (width - panel_width) // 2
        y = height - 94
        cv2.rectangle(frame, (x, y), (x + panel_width, y + 38), (16, 22, 28), -1)
        cv2.rectangle(frame, (x, y), (x + panel_width, y + 38), _ACCENT, 1)
        cls._put(frame, notice, (x + 17, y + 25), 0.48, _WHITE, 1)

    @classmethod
    def _draw_cooldown(
        cls, frame: np.ndarray, width: int, y: int, cooldown_frac: float
    ) -> None:
        import cv2

        bar_width, bar_height = 110, 8
        x = max(12, width - bar_width - 14)
        fraction = float(np.clip(cooldown_frac, 0.0, 1.0))
        cv2.rectangle(frame, (x, y), (x + bar_width, y + bar_height), (30, 40, 48), -1)
        fill = int(bar_width * fraction)
        if fill:
            cv2.rectangle(
                frame, (x, y), (x + fill, y + bar_height), _ACCENT, -1, cv2.LINE_AA
            )
        label = "READY" if fraction >= 1.0 else f"CHARGING {int(fraction * 100):d}%"
        cls._put(frame, label, (x, y + 23), 0.38, _GREEN if fraction >= 1.0 else _WHITE, 1)

    @staticmethod
    def _put(
        frame: np.ndarray,
        text: str,
        pos: tuple[int, int],
        scale: float,
        color: tuple[int, int, int],
        thickness: int = 2,
    ) -> None:
        import cv2

        cv2.putText(
            frame,
            text,
            pos,
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            _SHADOW,
            thickness + 2,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            text,
            pos,
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            color,
            thickness,
            cv2.LINE_AA,
        )
