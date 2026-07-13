"""Tests for M9 video, GIF, and screenshot exports."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from animevision.recording import GifExporter, VideoRecorder, save_screenshot


def _frame(width: int = 96, height: int = 64, value: int = 80) -> np.ndarray:
    frame = np.full((height, width, 3), value, dtype=np.uint8)
    cv2.circle(frame, (width // 2, height // 2), 12, (255, 80, 20), -1)
    return frame


def test_screenshot_round_trip(tmp_path) -> None:
    """PNG export preserves dimensions and visible pixels."""
    path = save_screenshot(_frame(), tmp_path / "shot.png")
    loaded = cv2.imread(str(path))

    assert path.exists()
    assert loaded is not None
    assert loaded.shape == (64, 96, 3)
    assert loaded[32, 48, 0] == 255


def test_video_recorder_produces_readable_mp4(tmp_path) -> None:
    """The configured writer flushes a short MP4 that OpenCV can read."""
    recorder = VideoRecorder("mp4v")
    path = tmp_path / "clip.mp4"
    recorder.start(path, (96, 64), 15)
    for value in range(12):
        recorder.write(_frame(value=40 + value * 5))
    recorder.stop()

    capture = cv2.VideoCapture(str(path))
    ok, decoded = capture.read()
    capture.release()
    assert path.exists() and path.stat().st_size > 0
    assert ok is True
    assert decoded.shape == (64, 96, 3)


def test_video_recorder_rejects_wrong_frame_size(tmp_path) -> None:
    """Resolution mismatch fails before producing a corrupt stream."""
    recorder = VideoRecorder()
    recorder.start(tmp_path / "clip.mp4", (96, 64), 15)
    with pytest.raises(ValueError):
        recorder.write(_frame(32, 32))
    recorder.stop()


def test_gif_exporter_caps_and_encodes_frames(tmp_path) -> None:
    """GIF capture samples source FPS, downsizes, caps duration, and loops."""
    from PIL import Image

    exporter = GifExporter()
    path = tmp_path / "loop.gif"
    exporter.start(path, (96, 64), 0.5, fps=6, source_fps=12, max_width=48)
    reached_cap = False
    for index in range(12):
        reached_cap = exporter.write(_frame(value=40 + index * 10)) or reached_cap
    exporter.stop()

    with Image.open(path) as image:
        assert image.size == (48, 32)
        assert image.n_frames == 3
        assert image.info.get("loop") == 0
    assert reached_cap is True
