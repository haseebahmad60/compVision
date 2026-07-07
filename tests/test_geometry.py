"""Tests for pure geometry helpers."""

from __future__ import annotations

from types import SimpleNamespace

from animevision.utils.geometry import (
    angle_between,
    distance,
    fingers_extended,
    landmark_to_pixel,
    thumb_points_up,
)


def test_landmark_to_pixel_clamps_to_frame() -> None:
    """Normalized coordinates become clamped image pixels."""
    point = SimpleNamespace(x=1.2, y=-0.2, z=0.0)

    assert landmark_to_pixel(point, width=640, height=480) == (639, 0)


def test_distance_supports_3d_points() -> None:
    """Distance uses x/y/z coordinates when present."""
    a = SimpleNamespace(x=0.0, y=0.0, z=0.0)
    b = SimpleNamespace(x=2.0, y=3.0, z=6.0)

    assert distance(a, b) == 7.0


def test_angle_between_returns_degrees_at_middle_point() -> None:
    """A right angle is reported as 90 degrees."""
    assert angle_between((1, 0), (0, 0), (0, 1)) == 90.0


def test_angle_between_handles_zero_length_vector() -> None:
    """Degenerate input returns 0 instead of raising."""
    assert angle_between((0, 0), (0, 0), (1, 0)) == 0.0


def test_fingers_extended_returns_five_flags() -> None:
    """Finger extension helper returns one flag per finger."""
    landmarks = [SimpleNamespace(x=0.0, y=1.0, z=0.0) for _ in range(21)]
    landmarks[2].x = 0.1
    landmarks[3].x = 0.2
    landmarks[4].x = 0.8
    for tip, pip in [(8, 6), (12, 10), (16, 14), (20, 18)]:
        landmarks[pip].y = 0.8
        landmarks[tip].y = 0.2
    hand = SimpleNamespace(landmarks=landmarks)

    assert fingers_extended(hand) == [True, True, True, True, True]


def test_thumb_points_up_uses_vertical_delta() -> None:
    """Thumbs-up helper compares thumb tip against the wrist."""
    landmarks = [SimpleNamespace(x=0.0, y=0.8, z=0.0) for _ in range(21)]
    landmarks[4].y = 0.2
    hand = SimpleNamespace(landmarks=landmarks)

    assert thumb_points_up(hand, min_vertical_delta=0.4) is True
    assert thumb_points_up(hand, min_vertical_delta=0.7) is False
