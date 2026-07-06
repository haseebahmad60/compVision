"""Regression tests for M1 window shutdown behavior."""

from __future__ import annotations

from animevision.app import App


class _FakeCv2:
    """Minimal cv2 stand-in that simulates a destroyed window."""

    class error(Exception):
        """Fake OpenCV error type."""

    @staticmethod
    def getWindowProperty(name: str, prop_id: int) -> float:
        """Raise the same way OpenCV does for a destroyed window."""
        raise _FakeCv2.error("NULL window")


def test_window_is_open_returns_false_for_destroyed_window() -> None:
    """A destroyed OpenCV window should end the loop without propagating."""
    assert App._window_is_open(_FakeCv2) is False
