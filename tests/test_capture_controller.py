"""Integration tests for M9 capture hotkey coordination."""

from __future__ import annotations

import numpy as np

from animevision.recording.capture_controller import CaptureController


def _controller(tmp_path) -> CaptureController:
    return CaptureController(
        (96, 64),
        video_fps=12,
        video_codec="mp4v",
        gif_fps=6,
        gif_duration_s=0.5,
        gif_max_width=48,
        notice_duration_s=1.0,
        output_root=tmp_path,
    )


def test_capture_controller_handles_video_and_screenshot_keys(tmp_path) -> None:
    """Letter fallbacks create valid output folders and toggle recording."""
    controller = _controller(tmp_path)
    frame = np.full((64, 96, 3), 90, dtype=np.uint8)

    assert controller.handle_key(ord("r"), ord("r"), frame) is True
    assert controller.recording is True
    controller.write(frame)
    controller.write(frame)
    controller.handle_key(ord("r"), ord("r"), frame)
    controller.handle_key(ord("s"), ord("s"), frame)

    assert controller.recording is False
    assert len(list((tmp_path / "recordings").glob("*.mp4"))) == 1
    assert len(list((tmp_path / "screenshots").glob("*.png"))) == 1


def test_capture_controller_auto_finishes_bounded_gif(tmp_path) -> None:
    """GIF capture stops itself once the configured sampled frame cap is reached."""
    controller = _controller(tmp_path)
    frame = np.full((64, 96, 3), 120, dtype=np.uint8)
    controller.handle_key(ord("g"), ord("g"), frame)
    assert controller.gif_capturing is True

    for _ in range(12):
        controller.write(frame)

    assert controller.gif_capturing is False
    assert len(list((tmp_path / "gifs").glob("*.gif"))) == 1
    assert "GIF saved" in controller.notice


def test_capture_notice_expires_by_dt(tmp_path) -> None:
    """Transient status text is driven by elapsed time, not frame count."""
    controller = _controller(tmp_path)
    frame = np.zeros((64, 96, 3), dtype=np.uint8)
    controller.handle_key(ord("s"), ord("s"), frame)
    controller.update(0.4)
    assert controller.notice
    controller.update(0.7)
    assert controller.notice == ""
