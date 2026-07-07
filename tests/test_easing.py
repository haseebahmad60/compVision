"""Tests for easing functions."""

from __future__ import annotations

from animevision.utils.easing import ease_in_out_cubic, ease_out_cubic


def test_ease_out_cubic() -> None:
    """Check start, end, and midpoint characteristics of ease_out_cubic."""
    assert ease_out_cubic(0.0) == 0.0
    assert ease_out_cubic(1.0) == 1.0

    # Easing out starts fast and slows down
    assert ease_out_cubic(0.5) > 0.5

    # Boundary clamping
    assert ease_out_cubic(-0.5) == 0.0
    assert ease_out_cubic(1.5) == 1.0


def test_ease_in_out_cubic() -> None:
    """Check start, end, and midpoint characteristics of ease_in_out_cubic."""
    assert ease_in_out_cubic(0.0) == 0.0
    assert ease_in_out_cubic(1.0) == 1.0
    assert ease_in_out_cubic(0.5) == 0.5

    # Boundary clamping
    assert ease_in_out_cubic(-0.1) == 0.0
    assert ease_in_out_cubic(1.1) == 1.0
