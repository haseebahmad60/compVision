"""Tests for visual compositing in EffectEngine."""

from __future__ import annotations

import numpy as np

from animevision.renderer.effect_engine import EffectEngine
from animevision.renderer.post_fx_controller import PostFxController


def test_effect_engine_composites_alpha() -> None:
    """Verifies alpha blending overlay onto raw camera frame."""
    engine = EffectEngine(size=(4, 4))

    # Raw BGR camera frame (solid gray (100, 100, 100))
    frame_bgr = np.full((4, 4, 3), 100, dtype=np.uint8)

    # Fill overlay with transparent blue: BGR=(255, 0, 0) with alpha=255 (fully opaque)
    engine.clear_overlay()
    engine.overlay_rgba[0, 0] = [255, 0, 0, 255]

    # Fill overlay with transparent green: BGR=(0, 255, 0) with alpha=128 (half opaque)
    engine.overlay_rgba[1, 1] = [0, 255, 0, 128]

    composed = engine.compose(frame_bgr)

    # Pixel [0,0] should be completely blue (255, 0, 0)
    assert np.all(composed[0, 0] == [255, 0, 0])

    # Pixel [1,1] should be blended: green * 0.5 + gray * 0.5 = 127.5
    # 0 * 0.5 + 100 * 0.5 = 50 (or 49 due to truncation)
    assert 49 <= composed[1, 1, 0] <= 50
    assert 177 <= composed[1, 1, 1] <= 178
    assert 49 <= composed[1, 1, 2] <= 50

    # Pixel [2,2] should remain unchanged (100, 100, 100)
    assert np.all(composed[2, 2] == [100, 100, 100])


def test_effect_engine_bloom_spreads_emissive_color() -> None:
    """Bloom should brighten pixels around an opaque effect."""
    engine = EffectEngine(size=(32, 32), bloom_enabled=True, bloom_downsample=4)
    frame = np.zeros((32, 32, 3), dtype=np.uint8)
    engine.overlay_rgba[16, 16] = [255, 255, 255, 255]

    composed = engine.compose(frame)

    assert np.all(composed[16, 16] == [255, 255, 255])
    assert composed[15, 15].max() > 0


def test_effect_engine_active_vignette_is_rendered_without_error() -> None:
    """An active vignette uses the reusable uint8 mask and darkens frame edges."""
    post_fx = PostFxController()
    post_fx.set_vignette(0.8)
    engine = EffectEngine(size=(32, 32), post_fx=post_fx)
    frame = np.full((32, 32, 3), 180, dtype=np.uint8)

    composed = engine.compose(frame)

    assert composed[0, 0].mean() < composed[16, 16].mean()
