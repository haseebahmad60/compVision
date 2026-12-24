"""Latest-frame perception worker that keeps inference off the render loop."""

from __future__ import annotations

import queue
import threading
from dataclasses import dataclass
from time import perf_counter
from typing import Protocol

from animevision.core.frame_pipeline import FrameContext
from animevision.utils.logger import get_logger
from animevision.vision.hands import HandResult
from animevision.vision.pose import PoseResult

__all__ = ["PerceptionResult", "PerceptionWorker"]

logger = get_logger(__name__)


class _HandTracker(Protocol):
    def update(self, ctx: FrameContext) -> list[HandResult]: ...

    def close(self) -> None: ...


class _PoseTracker(Protocol):
    def update(self, ctx: FrameContext) -> PoseResult: ...

    def close(self) -> None: ...


@dataclass(frozen=True)
class PerceptionResult:
    """Most recent completed tracking result."""

    hands: list[HandResult]
    pose: PoseResult
    frame_index: int
    processing_ms: float


@dataclass(frozen=True)
class _WorkItem:
    ctx: FrameContext
    need_hands: bool
    need_pose: bool


class PerceptionWorker:
    """Process only the freshest submitted frame on a background thread."""

    def __init__(self, hand_tracker: _HandTracker, pose_tracker: _PoseTracker) -> None:
        """Start a daemon worker that owns both tracker lifecycles."""
        self._hand_tracker = hand_tracker
        self._pose_tracker = pose_tracker
        self._queue: queue.Queue[_WorkItem | None] = queue.Queue(maxsize=1)
        self._result_lock = threading.Lock()
        self._result = PerceptionResult(
            hands=[],
            pose=PoseResult(landmarks=[], detected=False),
            frame_index=-1,
            processing_ms=0.0,
        )
        self._thread = threading.Thread(
            target=self._run,
            name="animevision-perception",
            daemon=True,
        )
        self._thread.start()

    def submit(self, ctx: FrameContext, *, need_hands: bool, need_pose: bool) -> None:
        """Queue the latest frame, replacing stale unprocessed work."""
        item = _WorkItem(ctx, need_hands, need_pose)
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self._queue.put_nowait(item)
            except queue.Full:
                pass

    def latest(self) -> PerceptionResult:
        """Return the newest completed result without blocking rendering."""
        with self._result_lock:
            return self._result

    def close(self, timeout: float = 2.0) -> None:
        """Stop the worker and release tracker resources."""
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        self._thread.join(timeout=timeout)
        if self._thread.is_alive():
            logger.warning("Perception worker did not stop within %.1f seconds", timeout)

    def _run(self) -> None:
        try:
            while True:
                item = self._queue.get()
                if item is None:
                    break
                started = perf_counter()
                try:
                    hands = self._hand_tracker.update(item.ctx) if item.need_hands else []
                    pose = (
                        self._pose_tracker.update(item.ctx)
                        if item.need_pose
                        else PoseResult(landmarks=[], detected=False)
                    )
                except Exception:  # noqa: BLE001 - one inference frame must not end the worker
                    logger.exception("Perception frame %d failed", item.ctx.frame_index)
                    continue
                result = PerceptionResult(
                    hands=hands,
                    pose=pose,
                    frame_index=item.ctx.frame_index,
                    processing_ms=(perf_counter() - started) * 1000.0,
                )
                with self._result_lock:
                    self._result = result
        finally:
            self._hand_tracker.close()
            self._pose_tracker.close()
