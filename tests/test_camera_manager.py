"""Tests for the M1 FakeCamera."""

from __future__ import annotations


def test_fake_camera_returns_bgr_frames(fake_camera) -> None:
    """FakeCamera returns correctly sized synthetic BGR frames."""
    fake_camera.start()

    frame = fake_camera.read()

    assert frame.shape == (48, 64, 3)
    assert frame.dtype.name == "uint8"


def test_fake_camera_reuses_buffer(fake_camera) -> None:
    """FakeCamera avoids per-frame image allocation by reusing its frame."""
    first = fake_camera.read()
    second = fake_camera.read()

    assert first is second
