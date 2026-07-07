"""Math easing helper functions."""

from __future__ import annotations

__all__ = ["ease_out_cubic", "ease_in_out_cubic"]


def ease_out_cubic(t: float) -> float:
    """Ease out cubic interpolation.

    Args:
        t: Normalized time between 0.0 and 1.0.
    """
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    """Ease in out cubic interpolation.

    Args:
        t: Normalized time between 0.0 and 1.0.
    """
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        return 4.0 * t ** 3
    return 1.0 - (-2.0 * t + 2.0) ** 3 / 2.0
