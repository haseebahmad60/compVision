"""Tests for debug overlay helper logic."""

from __future__ import annotations

from animevision.ui.debug_overlay import DebugOverlay
from animevision.vision.hands import HandResult
from animevision.vision.pose import PoseResult


def test_status_lines_include_tracker_status() -> None:
    """Debug overlay status text exposes hand count, confidence, and pose status."""
    hands = [
        HandResult(
            landmarks=[],
            handedness="Right",
            wrist_pixel=(0, 0),
            confidence=0.75,
            detected=True,
        )
    ]
    pose = PoseResult(landmarks=[], detected=True)

    lines = DebugOverlay.status_lines(hands, pose)

    assert "Hands detected: 1" in lines[0]
    assert "0.75" in lines[0]
    assert "Right 0.75" in lines[1]
    assert "Pose: detected" in lines[2]


def test_status_lines_handles_missing_results() -> None:
    """No detections still produce stable status text."""
    lines = DebugOverlay.status_lines([], None)

    assert "Hands detected: 0" in lines[0]
    assert "Pose: not detected" in lines[2]
