"""Time-driven tween animation controller."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

__all__ = ["Tween", "AnimationController"]


@dataclass
class Tween:
    """Represents a single timed parameter transition."""

    start_val: float
    end_val: float
    duration: float
    easing_fn: Callable[[float], float]
    callback: Callable[[float], None]
    on_complete: Callable[[], None] | None = None
    elapsed: float = 0.0
    completed: bool = False

    def update(self, dt: float) -> None:
        """Advance time and evaluate easing callback."""
        if self.completed:
            return
        self.elapsed += dt
        t = min(self.elapsed / self.duration, 1.0)
        eased_t = self.easing_fn(t)
        current_val = self.start_val + (self.end_val - self.start_val) * eased_t
        self.callback(current_val)
        if t >= 1.0:
            self.completed = True
            if self.on_complete:
                self.on_complete()


class AnimationController:
    """Manages collection of active running Tweens."""

    def __init__(self) -> None:
        """Create the animation controller."""
        self.tweens: list[Tween] = []

    def start(self, tween: Tween) -> None:
        """Register and start a new tween."""
        self.tweens.append(tween)

    def update(self, dt: float) -> None:
        """Update all active tweens and remove completed ones."""
        for tween in self.tweens:
            tween.update(dt)
        self.tweens = [t for t in self.tweens if not t.completed]
