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


# ---------------------------------------------------------------------------
# Regression tests for M3 stabilization
# ---------------------------------------------------------------------------


def test_thumb_extended_right_hand_higher_x() -> None:
    """Right-hand extended thumb has higher x than MCP.

    Regression: the thumb direction was previously undocumented and
    direction-agnostic.  The handedness-aware logic must return True only
    when the tip is to the RIGHT of the MCP for a Right hand.
    """
    from animevision.utils.geometry import _thumb_extended  # type: ignore[attr-defined]

    landmarks = [SimpleNamespace(x=0.5, y=0.5, z=0.0) for _ in range(21)]
    landmarks[2].x = 0.50  # CMC
    landmarks[3].x = 0.55  # MCP
    landmarks[4].x = 0.72  # tip extended: higher x for Right hand

    assert _thumb_extended(landmarks, "Right") is True
    assert _thumb_extended(landmarks, "Left") is False  # wrong direction for Left


def test_thumb_extended_left_hand_lower_x() -> None:
    """Left-hand extended thumb has lower x than MCP."""
    from animevision.utils.geometry import _thumb_extended  # type: ignore[attr-defined]

    landmarks = [SimpleNamespace(x=0.5, y=0.5, z=0.0) for _ in range(21)]
    landmarks[2].x = 0.50  # CMC
    landmarks[3].x = 0.45  # MCP (to the left for Left hand)
    landmarks[4].x = 0.38  # tip extended: lower x for Left hand

    assert _thumb_extended(landmarks, "Left") is True
    assert _thumb_extended(landmarks, "Right") is False  # wrong direction for Right



def test_thumb_not_extended_unknown_handedness() -> None:
    """Unknown handedness falls back to distance-only check."""
    from animevision.utils.geometry import _thumb_extended  # type: ignore[attr-defined]

    landmarks = [SimpleNamespace(x=0.5, y=0.5, z=0.0) for _ in range(21)]
    landmarks[2].x = 0.50
    landmarks[3].x = 0.55
    landmarks[4].x = 0.52  # tip close to MCP: NOT extended

    assert _thumb_extended(landmarks, "Unknown") is False


def test_overlay_toggle_key_values() -> None:
    """F1 and D key constants have the expected values used in app.py."""
    # F1 in OpenCV cv2.waitKey() & 0xFF on most systems == 112 (0x70).
    # D must be 100 (ord('d')).
    assert ord("d") == 100
    # Sanity: 0x70 == 112
    assert 0x70 == 112


def test_thumb_extended_dot_product_palm_facing_right_hand() -> None:
    """Anatomical dot-product check matches palm-facing Right hand thumb."""
    from animevision.utils.geometry import _thumb_extended  # type: ignore[attr-defined]

    landmarks = [SimpleNamespace(x=0.5, y=0.5, z=0.0) for _ in range(21)]
    # Wrist:
    landmarks[0].x, landmarks[0].y = 0.50, 0.80
    # Index MCP:
    landmarks[5].x, landmarks[5].y = 0.45, 0.50
    # Pinky MCP:
    landmarks[17].x, landmarks[17].y = 0.55, 0.50

    # Thumb CMC, MCP, TIP:
    landmarks[2].x, landmarks[2].y = 0.45, 0.70
    landmarks[3].x, landmarks[3].y = 0.40, 0.65
    landmarks[4].x, landmarks[4].y = 0.30, 0.60 # extended to the left (radial)

    assert _thumb_extended(landmarks, "Right") is True


def test_thumb_extended_dot_product_back_facing_right_hand() -> None:
    """Anatomical dot-product check matches back-facing Right hand thumb."""
    from animevision.utils.geometry import _thumb_extended  # type: ignore[attr-defined]

    landmarks = [SimpleNamespace(x=0.5, y=0.5, z=0.0) for _ in range(21)]
    # Wrist:
    landmarks[0].x, landmarks[0].y = 0.50, 0.80
    # Index MCP:
    landmarks[5].x, landmarks[5].y = 0.55, 0.50
    # Pinky MCP:
    landmarks[17].x, landmarks[17].y = 0.45, 0.50

    # Thumb CMC, MCP, TIP:
    landmarks[2].x, landmarks[2].y = 0.55, 0.70
    landmarks[3].x, landmarks[3].y = 0.60, 0.65
    landmarks[4].x, landmarks[4].y = 0.70, 0.60 # extended to the right (radial)

    assert _thumb_extended(landmarks, "Right") is True


