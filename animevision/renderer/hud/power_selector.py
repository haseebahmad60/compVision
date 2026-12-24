"""Compact enabled-power selector for repeated keyboard switching."""

from __future__ import annotations

from typing import TYPE_CHECKING

import cv2
import numpy as np

if TYPE_CHECKING:
    from animevision.powers.base_power import BasePower

__all__ = ["PowerSelector"]


class PowerSelector:
    """Draw a timed bottom strip listing enabled powers and number keys."""

    def __init__(self, visible_duration_s: float = 2.4) -> None:
        """Create a hidden selector with configurable reveal duration."""
        self._duration = visible_duration_s
        self._remaining = visible_duration_s
        self.pinned = False

    @property
    def visible(self) -> bool:
        """Return whether the selector should currently render."""
        return self.pinned or self._remaining > 0.0

    def reveal(self) -> None:
        """Show the selector for its configured duration."""
        self._remaining = self._duration

    def toggle(self) -> None:
        """Toggle persistent selector visibility."""
        self.pinned = not self.pinned
        self.reveal()

    def update(self, dt: float) -> None:
        """Advance the reveal timeout."""
        if not self.pinned:
            self._remaining = max(0.0, self._remaining - max(0.0, dt))

    def draw(
        self,
        frame: np.ndarray,
        powers: dict[str, BasePower],
        keybinds: dict[int, str],
        active_name: str | None,
    ) -> None:
        """Render enabled powers as stable, evenly sized selector cells."""
        if not self.visible or not powers:
            return
        height, width = frame.shape[:2]
        all_names = list(powers)
        active_index = all_names.index(active_name) if active_name in all_names else 0
        page_start = (active_index // 9) * 9
        names = all_names[page_start : page_start + 9]
        margin = 14
        gap = 6
        strip_height = 58
        cell_width = max(88, min(190, (width - margin * 2 - gap * (len(names) - 1)) // len(names)))
        total_width = cell_width * len(names) + gap * (len(names) - 1)
        start_x = max(margin, (width - total_width) // 2)
        y = height - strip_height - margin
        reverse_keys = {name: key for key, name in keybinds.items()}
        for index, name in enumerate(names):
            x = start_x + index * (cell_width + gap)
            selected = name == active_name
            fill = (32, 40, 50) if not selected else (52, 72, 86)
            accent = (155, 180, 200) if not selected else (80, 225, 255)
            cv2.rectangle(frame, (x, y), (x + cell_width, y + strip_height), fill, -1)
            cv2.rectangle(frame, (x, y), (x + cell_width, y + strip_height), accent, 2)
            key = reverse_keys.get(name)
            label = powers[name].display_name.upper()
            if len(label) > 18:
                label = label[:15] + "..."
            key_label = chr(key) if key is not None else "--"
            cv2.putText(
                frame,
                key_label,
                (x + 10, y + 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                accent,
                2,
            )
            cv2.putText(
                frame,
                label,
                (x + 10, y + 44),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.38,
                (240, 245, 248),
                1,
                cv2.LINE_AA,
            )
