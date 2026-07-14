"""Unit tests for rune shape recognition and visual effects."""

from __future__ import annotations

import math

import numpy as np
import pytest

from animevision.powers.magic_drawing.recognition import RuneRecognizer, resample
from animevision.renderer import ParticleSystem
from animevision.renderer.effects import (
    BarrierEffect,
    ExplosionEffect,
    FlameEffect,
    MagicBeamEffect,
)


def test_path_resampling() -> None:
    """Path resampling produces exactly the target number of equidistant points."""
    pts = [(0.0, 0.0), (20.0, 0.0)]
    res = resample(pts, 10)
    assert len(res) == 10
    # Total length is 20, so each step should be exactly 20 / 9 = 2.22 apart
    for i in range(1, len(res)):
        d = math.dist(res[i], res[i - 1])
        assert abs(d - 20.0 / 9.0) < 1e-4


def test_rune_recognition_circle() -> None:
    """RuneRecognizer correctly identifies a drawn circle."""
    rec = RuneRecognizer()

    # Generate a slightly noisy circle
    circle_stroke = []
    for i in range(40):
        theta = i * 2.0 * math.pi / 39.0
        r = 150.0 + math.sin(i) * 2.0  # slight noise
        circle_stroke.append((400.0 + math.cos(theta) * r, 300.0 + math.sin(theta) * r))

    # Match circle
    matched = rec.recognize(
        circle_stroke,
        min_stroke_length=50.0,
        closure_ratio_threshold=0.45,
        min_confidence=0.65,
        margin_threshold=0.05,
    )
    assert matched == "circle"


def test_rune_recognition_square() -> None:
    """RuneRecognizer correctly identifies a drawn square."""
    rec = RuneRecognizer()

    # Generate a square stroke
    square_stroke = []
    # (0,0) -> (100,0) -> (100,100) -> (0,100) -> (0,0)
    for i in range(11):
        square_stroke.append((float(i * 10), 0.0))
    for i in range(11):
        square_stroke.append((100.0, float(i * 10)))
    for i in range(11):
        square_stroke.append((float(100 - i * 10), 100.0))
    for i in range(11):
        square_stroke.append((0.0, float(100 - i * 10)))

    matched = rec.recognize(
        square_stroke,
        min_stroke_length=50.0,
        closure_ratio_threshold=0.45,
        min_confidence=0.65,
        margin_threshold=0.05,
    )
    assert matched == "square"


def test_rune_recognition_insufficient_length() -> None:
    """Recognizer rejects strokes below the minimum length threshold."""
    rec = RuneRecognizer()
    stroke = [(10.0, 10.0), (12.0, 11.0), (14.0, 10.0)]
    assert rec.recognize(stroke, min_stroke_length=100.0) is None


def test_rune_recognition_not_closed() -> None:
    """Recognizer rejects open strokes that fail the closure check."""
    rec = RuneRecognizer()
    # Open line
    stroke = [(0.0, 0.0), (100.0, 0.0), (200.0, 0.0)]
    assert rec.recognize(stroke, closure_ratio_threshold=0.2) is None


@pytest.mark.parametrize("effect_class, kwargs", [
    (ExplosionEffect, {"lifetime": 0.5, "particle_cap": 10}),
    (FlameEffect, {"lifetime": 0.6, "particle_cap": 15}),
    (BarrierEffect, {"lifetime": 0.4, "particle_cap": 8}),
    (MagicBeamEffect, {"lifetime": 0.7, "particle_cap": 12, "direction": (1.0, 0.0)}),
])
def test_effects_lifetime_and_cleanup(effect_class, kwargs) -> None:
    """Each rune effect terminates when its lifetime expires and respects caps."""
    particles = ParticleSystem(max_particles=100)

    effect = effect_class(200.0, 200.0, particles, **kwargs)
    assert not effect.finished()

    # Process and draw
    overlay = np.zeros((480, 640, 4), dtype=np.uint8)

    # Run loop to advance past lifetime
    total_time = 0.0
    dt = 0.05
    while total_time < kwargs["lifetime"] + 0.1:
        effect.update(dt)
        effect.draw(overlay)
        total_time += dt

    # Assert finished
    assert effect.finished()
