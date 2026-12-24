"""Wrist trajectory tracking Flowing Dance power plugin."""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING, Any

import numpy as np

from animevision.powers.base_power import BasePower
from animevision.powers.flowing_dance.gestures import classify_flowing_dance
from animevision.powers.flowing_dance.visuals import FlowingDanceVisuals

if TYPE_CHECKING:
    from animevision.powers.power_context import PowerContext
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

__all__ = ["FlowingDancePower"]


class FlowingDancePower(BasePower):
    """Trace wrist trajectories to draw a persistent curved water trail."""

    name = "flowing_dance"
    display_name = "Flowing Dance"
    version = "1.0.0"
    needs_hands = True
    needs_pose = False

    def __init__(self) -> None:
        """Create an inactive flowing dance power."""
        super().__init__()
        self.state = "active"
        self._age = 0.0
        self._cfg: dict[str, Any] = {}
        self._visuals: FlowingDanceVisuals | None = None
        self._trail_points: deque[tuple[float, float]] = deque(maxlen=60)

    def setup(self, ctx: PowerContext) -> None:
        """Load power settings and allocate drawing templates."""
        super().setup(ctx)
        self._cfg = self._config("", {})
        if not isinstance(self._cfg, dict):
            self._cfg = {}

        max_len = int(self._cfg.get("max_trail_length", 60))
        self._trail_points = deque(maxlen=max_len)

        self._visuals = FlowingDanceVisuals(self._cfg)
        self._reset()

    def teardown(self) -> None:
        """Clear active templates on plugin disable."""
        self._reset()
        super().teardown()

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Trace detected hand wrist coordinates into the rolling trail buffer."""
        del pose
        self._age += max(0.0, dt)

        claim = classify_flowing_dance(hands, self._cfg)

        if claim is not None:
            # Retrieve active hand's wrist coordinates
            detected_hands = [h for h in hands if h.detected]
            if detected_hands:
                best_hand = max(detected_hands, key=lambda h: h.confidence)
                wx, wy = best_hand.wrist_pixel
                self._trail_points.append((float(wx), float(wy)))
        else:
            # Decay the trail if tracking is lost or hand is stationary
            if self._trail_points:
                self._trail_points.popleft()

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Render the persistent water trail."""
        if self._visuals is None or self.ctx is None:
            return

        self._visuals.draw_trail(
            overlay_rgba,
            list(self._trail_points),
            self.ctx.particles,
        )

    def fire_debug(self, origin: tuple[float, float], direction: tuple[float, float]) -> None:
        """Populate mock trail coordinates for previews and benchmarks."""
        del direction
        cx, cy = origin
        self._trail_points.clear()

        # Generate a figure-8 infinity shape for previewing
        for i in range(40):
            t = i * 0.15
            x = cx + 200.0 * np.sin(t)
            y = cy + 100.0 * np.sin(2.0 * t)
            self._trail_points.append((x, y))

    def status(self) -> dict[str, Any]:
        """Expose current state details to the HUD."""
        return {
            "state": self.state,
            "points_count": len(self._trail_points),
        }

    def cooldown_fraction(self) -> float:
        """Return phase progress for the HUD bar."""
        return 1.0

    def _reset(self) -> None:
        self._age = 0.0
        self._trail_points.clear()
