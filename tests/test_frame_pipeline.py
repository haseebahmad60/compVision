"""Tests for frame normalization."""

from __future__ import annotations

import time

from animevision.core.frame_pipeline import FramePipeline


def test_process_converts_bgr_to_rgb_without_mirroring(synthetic_bgr) -> None:
    """RGB output swaps color channels while preserving geometry."""
    pipeline = FramePipeline(mirror=False)

    ctx = pipeline.process(synthetic_bgr)

    assert tuple(ctx.image_bgr[0, 0]) == (255, 0, 0)
    assert tuple(ctx.image_rgb[0, 0]) == (0, 0, 255)
    assert ctx.frame_index == 0


def test_process_mirrors_frame(synthetic_bgr) -> None:
    """Mirror mode flips the BGR frame horizontally."""
    pipeline = FramePipeline(mirror=True)

    ctx = pipeline.process(synthetic_bgr)

    assert tuple(ctx.image_bgr[0, 0]) == (0, 0, 255)
    assert tuple(ctx.image_bgr[0, 2]) == (255, 0, 0)


def test_dt_is_positive_after_first_frame(synthetic_bgr) -> None:
    """The second processed frame has a positive monotonic dt."""
    pipeline = FramePipeline(mirror=False)

    first = pipeline.process(synthetic_bgr)
    time.sleep(0.001)
    second = pipeline.process(synthetic_bgr)

    assert first.dt == 0.0
    assert second.dt > 0.0
    assert second.frame_index == 1
