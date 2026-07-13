"""Tests for the MediaPipe Pose adapter."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from animevision.core.frame_pipeline import FrameContext


def test_pose_tracker_converts_mediapipe_results(monkeypatch) -> None:
    """PoseTracker returns PoseResult dataclasses."""
    _install_fake_mediapipe(monkeypatch, _pose_results())
    from animevision.vision.pose import PoseResult, PoseTracker

    result = PoseTracker().update(_frame_context())

    assert isinstance(result, PoseResult)
    assert result.detected is True
    assert len(result.landmarks) == 33
    assert result.landmarks[0].visibility == 0.8


def test_pose_tracker_returns_null_object_when_none_detected(monkeypatch) -> None:
    """No pose is represented by PoseResult(detected=False)."""
    _install_fake_mediapipe(monkeypatch, SimpleNamespace(pose_landmarks=None))
    from animevision.vision.pose import PoseTracker

    result = PoseTracker().update(_frame_context())

    assert result.detected is False
    assert result.landmarks == []


def test_pose_tracker_lazy_initialization(monkeypatch) -> None:
    """PoseTracker does not initialize MediaPipe until update is called."""
    initialized = False

    class FakePose:
        def __init__(self, **kwargs) -> None:
            nonlocal initialized
            initialized = True

        def process(self, image):
            return SimpleNamespace(pose_landmarks=None)

        def close(self) -> None:
            pass

    fake = SimpleNamespace(
        solutions=SimpleNamespace(
            pose=SimpleNamespace(Pose=FakePose),
            hands=SimpleNamespace(Hands=object),
        )
    )
    monkeypatch.setitem(__import__("sys").modules, "mediapipe", fake)

    from animevision.vision.pose import PoseTracker

    tracker = PoseTracker()
    assert not tracker._initialized
    assert not initialized

    tracker.update(_frame_context())
    assert tracker._initialized
    assert initialized


def _frame_context() -> FrameContext:
    image = np.zeros((10, 20, 3), dtype=np.uint8)
    return FrameContext(
        image_bgr=image.copy(), image_rgb=image, dt=0.0, frame_index=0, timestamp=0.0
    )


def _pose_results() -> SimpleNamespace:
    landmarks = [SimpleNamespace(x=0.1, y=0.2, z=0.3, visibility=0.8) for _ in range(33)]
    return SimpleNamespace(pose_landmarks=SimpleNamespace(landmark=landmarks))


def _install_fake_mediapipe(monkeypatch, pose_results) -> None:
    class FakePose:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def process(self, image):
            return pose_results

        def close(self) -> None:
            pass

    fake = SimpleNamespace(
        solutions=SimpleNamespace(
            pose=SimpleNamespace(Pose=FakePose),
            hands=SimpleNamespace(Hands=object),
        )
    )
    monkeypatch.setitem(__import__("sys").modules, "mediapipe", fake)
