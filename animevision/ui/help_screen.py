"""In-app controls reference toggled by the H key."""

from __future__ import annotations

import cv2
import numpy as np

__all__ = ["HelpScreen"]

_CONTROLS = (
    ("0-9", "Select bound power"),
    ("[ / ]", "Previous or next power"),
    ("P", "Pin power selector"),
    ("D / F1", "Vision diagnostics"),
    ("R / F12", "Start or stop MP4 recording"),
    ("S / F11", "Save screenshot"),
    ("G", "Capture short GIF loop"),
    ("W", "Fire active power demo"),
    ("H", "Close controls"),
    ("ESC", "Quit"),
)


class HelpScreen:
    """Draw a centered, readable controls overlay without per-frame buffers."""

    def __init__(self, opacity: float = 0.82) -> None:
        """Create a hidden help overlay."""
        self.visible = False
        self._opacity = opacity
        self._shade: np.ndarray | None = None

    def toggle(self) -> None:
        """Toggle help visibility."""
        self.visible = not self.visible

    def draw(self, frame: np.ndarray) -> None:
        """Dim the scene and render the complete controls list."""
        if not self.visible:
            return
        if self._shade is None or self._shade.shape != frame.shape:
            self._shade = np.zeros_like(frame)
        cv2.addWeighted(frame, 1.0 - self._opacity, self._shade, self._opacity, 0, dst=frame)
        height, width = frame.shape[:2]
        panel_width = min(520, width - 32)
        panel_height = min(500, height - 32)
        left = (width - panel_width) // 2
        top = (height - panel_height) // 2
        cv2.rectangle(frame, (left, top), (left + panel_width, top + panel_height), (18, 24, 32), -1)
        cv2.rectangle(frame, (left, top), (left + panel_width, top + panel_height), (80, 225, 255), 2)
        cv2.putText(
            frame,
            "ANIMEVISION CONTROLS",
            (left + 28, top + 48),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.72,
            (80, 225, 255),
            2,
            cv2.LINE_AA,
        )
        row_y = top + 88
        row_step = max(32, (panel_height - 118) // len(_CONTROLS))
        for key, action in _CONTROLS:
            cv2.putText(frame, key, (left + 30, row_y), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 210, 90), 2)
            cv2.putText(frame, action, (left + 150, row_y), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (235, 240, 244), 1, cv2.LINE_AA)
            row_y += row_step
