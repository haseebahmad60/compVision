"""Hotkey-driven coordination of M9 capture services."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np

from animevision.recording.gif_exporter import GifExporter
from animevision.recording.screenshot import save_screenshot
from animevision.recording.video_recorder import VideoRecorder

__all__ = ["CaptureController"]

_F11_CODES = frozenset((7_995_392, 65_480))
_F12_CODES = frozenset((8_060_928, 65_481))


class CaptureController:
    """Own capture lifecycles and translate input into bounded export actions."""

    def __init__(
        self,
        size: tuple[int, int],
        *,
        video_fps: int,
        video_codec: str,
        gif_fps: int,
        gif_duration_s: float,
        gif_max_width: int,
        notice_duration_s: float,
        output_root: str | Path = "data",
    ) -> None:
        """Create inactive capture services using validated settings."""
        self._size = size
        self._video_fps = video_fps
        self._gif_fps = gif_fps
        self._gif_duration_s = gif_duration_s
        self._gif_max_width = gif_max_width
        self._notice_duration_s = notice_duration_s
        self._root = Path(output_root)
        self._video = VideoRecorder(video_codec)
        self._gif = GifExporter()
        self.notice = ""
        self._notice_age = 0.0

    @property
    def recording(self) -> bool:
        """Return whether MP4 recording is active."""
        return self._video.active

    @property
    def gif_capturing(self) -> bool:
        """Return whether a GIF loop is being collected."""
        return self._gif.active

    def handle_key(self, raw_key: int, ascii_key: int, frame: np.ndarray) -> bool:
        """Handle capture keys and return whether one was consumed."""
        if raw_key in _F12_CODES or ascii_key == ord("r"):
            self._toggle_video()
            return True
        if raw_key in _F11_CODES or ascii_key == ord("s"):
            path = self._path("screenshots", "png")
            save_screenshot(frame, path)
            self._set_notice(f"Screenshot saved: {path.name}")
            return True
        if ascii_key == ord("g"):
            self._toggle_gif()
            return True
        return False

    def write(self, frame: np.ndarray) -> None:
        """Append the presented frame to active capture services."""
        self._video.write(frame)
        if self._gif.write(frame):
            path = self._gif.stop()
            if path:
                self._set_notice(f"GIF saved: {path.name}")

    def update(self, dt: float) -> None:
        """Age transient notices using frame delta time."""
        if not self.notice:
            return
        self._notice_age += max(0.0, dt)
        if self._notice_age >= self._notice_duration_s:
            self.notice = ""
            self._notice_age = 0.0

    def close(self) -> None:
        """Flush all active outputs during application shutdown."""
        if self._video.active:
            self._video.stop()
        if self._gif.active:
            self._gif.stop()

    def _toggle_video(self) -> None:
        if self._video.active:
            path = self._video.stop()
            if path:
                self._set_notice(f"Recording saved: {path.name}")
            return
        path = self._path("recordings", "mp4")
        self._video.start(path, self._size, self._video_fps)
        self._set_notice("Recording started")

    def _toggle_gif(self) -> None:
        if self._gif.active:
            path = self._gif.stop()
            if path:
                self._set_notice(f"GIF saved: {path.name}")
            return
        path = self._path("gifs", "gif")
        self._gif.start(
            path,
            self._size,
            self._gif_duration_s,
            fps=self._gif_fps,
            source_fps=self._video_fps,
            max_width=self._gif_max_width,
        )
        self._set_notice("GIF capture started")

    def _path(self, folder: str, extension: str) -> Path:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        return self._root / folder / f"animevision_{stamp}.{extension}"

    def _set_notice(self, message: str) -> None:
        self.notice = message
        self._notice_age = 0.0
