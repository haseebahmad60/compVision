"""Tests for non-blocking latest-frame perception."""

from __future__ import annotations

import time

import numpy as np

from animevision.core.frame_pipeline import FrameContext
from animevision.vision.perception_worker import PerceptionWorker
from animevision.vision.pose import PoseResult


class _FakeHandTracker:
    def __init__(self) -> None:
        self.calls = 0
        self.closed = False

    def update(self, ctx: FrameContext) -> list:
        self.calls += 1
        return []

    def close(self) -> None:
        self.closed = True


class _FakePoseTracker:
    def __init__(self) -> None:
        self.calls = 0
        self.closed = False

    def update(self, ctx: FrameContext) -> PoseResult:
        self.calls += 1
        return PoseResult([], detected=True)

    def close(self) -> None:
        self.closed = True


def _frame(index: int) -> FrameContext:
    image = np.zeros((2, 2, 3), dtype=np.uint8)
    return FrameContext(image, image, 1 / 30, index, float(index))


def test_worker_returns_without_blocking_and_honors_tracker_flags() -> None:
    """A submitted frame completes asynchronously and skips disabled trackers."""
    hands = _FakeHandTracker()
    pose = _FakePoseTracker()
    worker = PerceptionWorker(hands, pose)
    worker.submit(_frame(7), need_hands=False, need_pose=True)

    deadline = time.monotonic() + 1.0
    while worker.latest().frame_index != 7 and time.monotonic() < deadline:
        time.sleep(0.005)
    result = worker.latest()
    worker.close()

    assert result.frame_index == 7
    assert result.pose.detected is True
    assert hands.calls == 0
    assert pose.calls == 1
    assert hands.closed is True
    assert pose.closed is True
