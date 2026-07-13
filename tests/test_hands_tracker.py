"""Tests for the MediaPipe Hands adapter."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from animevision.core.frame_pipeline import FrameContext


def test_hand_tracker_converts_mediapipe_results(monkeypatch) -> None:
    """HandTracker returns project dataclasses, not MediaPipe objects."""
    _install_fake_mediapipe(monkeypatch, hand_results=_hand_results(), pose_results=None)
    from animevision.vision.hands import HandResult, HandTracker

    tracker = HandTracker(max_num_hands=1)
    ctx = _frame_context()

    hands = tracker.update(ctx)

    assert len(hands) == 1
    assert isinstance(hands[0], HandResult)
    assert hands[0].detected is True
    assert hands[0].handedness == "Right"
    assert hands[0].confidence == 0.91
    assert len(hands[0].landmarks) == 21
    assert hands[0].wrist_pixel == (0, 0)


def test_hand_tracker_returns_empty_list_when_none_detected(monkeypatch) -> None:
    """No hands are represented as an empty list."""
    _install_fake_mediapipe(
        monkeypatch, hand_results=SimpleNamespace(multi_hand_landmarks=[]), pose_results=None
    )
    from animevision.vision.hands import HandTracker

    assert HandTracker().update(_frame_context()) == []


def _frame_context() -> FrameContext:
    image = np.zeros((10, 20, 3), dtype=np.uint8)
    return FrameContext(
        image_bgr=image.copy(), image_rgb=image, dt=0.0, frame_index=0, timestamp=0.0
    )


def _hand_results() -> SimpleNamespace:
    landmarks = [SimpleNamespace(x=i / 20, y=i / 20, z=0.0) for i in range(21)]
    hand = SimpleNamespace(landmark=landmarks)
    handedness = SimpleNamespace(classification=[SimpleNamespace(label="Right", score=0.91)])
    return SimpleNamespace(multi_hand_landmarks=[hand], multi_handedness=[handedness])


def _install_fake_mediapipe(monkeypatch, hand_results, pose_results) -> None:
    class FakeHands:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def process(self, image):
            return hand_results

        def close(self) -> None:
            pass

    class FakePose:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def process(self, image):
            return pose_results

        def close(self) -> None:
            pass

    fake = SimpleNamespace(
        solutions=SimpleNamespace(
            hands=SimpleNamespace(Hands=FakeHands),
            pose=SimpleNamespace(Pose=FakePose),
        )
    )
    monkeypatch.setitem(__import__("sys").modules, "mediapipe", fake)
