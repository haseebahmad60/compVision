"""Render and benchmark a deterministic 720p M8 visual showcase."""

from __future__ import annotations

import math
from pathlib import Path
from time import perf_counter
from unittest.mock import MagicMock

import cv2
import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus, GestureStartedEvent
from animevision.gesture.gesture_types import GestureType
from animevision.powers.kamehameha.power import KamehamehaPower
from animevision.powers.magic_drawing.power import MagicDrawingPower
from animevision.powers.power_context import PowerContext
from animevision.renderer.effect_engine import EffectEngine
from animevision.renderer.particles import ParticleSystem
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult

SIZE = (1280, 720)


def _context(config: ConfigManager, particles: ParticleSystem, bus: EventBus) -> PowerContext:
    return PowerContext(
        config=config,
        particles=particles,
        effects=MagicMock(),
        animation=MagicMock(),
        events=bus,
        frame_size=SIZE,
    )


def _hand(x: float, y: float) -> HandResult:
    landmarks = [Landmark(x=x, y=y, z=0.0) for _ in range(21)]
    landmarks[8] = Landmark(x=x, y=y, z=0.0)
    return HandResult(landmarks, "Right", (int(x * SIZE[0]), int(y * SIZE[1])), 1.0, True)


def _background() -> np.ndarray:
    frame = np.full((SIZE[1], SIZE[0], 3), (16, 20, 28), dtype=np.uint8)
    for y in range(0, SIZE[1], 48):
        cv2.line(frame, (0, y), (SIZE[0], y), (24, 31, 42), 1, cv2.LINE_AA)
    for x in range(0, SIZE[0], 48):
        cv2.line(frame, (x, 0), (x, SIZE[1]), (22, 28, 38), 1, cv2.LINE_AA)
    cv2.rectangle(frame, (0, 0), (SIZE[0] // 2, SIZE[1]), (20, 24, 34), -1)
    return frame


def main() -> None:
    """Build powers, paint a rune, render a beam, save, and print frame timings."""
    config = ConfigManager("config/default.yaml", "config/powers.yaml")
    particles = ParticleSystem(config.config.renderer.max_particles)
    kame = KamehamehaPower()
    drawing = MagicDrawingPower()
    kame.setup(_context(config, particles, EventBus()))
    drawing_bus = EventBus()
    drawing.setup(_context(config, particles, drawing_bus))

    drawing_bus.publish(GestureStartedEvent("Right", GestureType.POINT))
    for index in range(110):
        angle = index / 109 * math.tau * 2.4
        radius = 0.045 + index / 109 * 0.17
        x = 0.76 + math.cos(angle) * radius
        y = 0.50 + math.sin(angle) * radius * 0.92
        drawing.update([_hand(x, y)], None, 1 / 60)

    kame.fire_debug((360.0, 585.0), (0.12, -1.0))
    kame.update([], None, 0.10)
    particles.update(1 / 60)

    engine = EffectEngine(
        SIZE,
        bloom_enabled=True,
        bloom_strength=config.config.renderer.bloom_strength,
        bloom_passes=config.config.renderer.bloom_passes,
        bloom_downsample=config.config.renderer.bloom_downsample,
    )
    background = _background()

    engine.clear_overlay()
    particles.draw(engine.overlay_rgba)
    kame.draw(engine.overlay_rgba)
    drawing.draw(engine.overlay_rgba)
    preview = engine.compose(background).copy()
    output = Path("data/previews/m8_showcase.png")
    output.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output), preview)

    timings: list[float] = []
    draw_timings: list[float] = []
    compose_timings: list[float] = []
    for _ in range(90):
        started = perf_counter()
        engine.clear_overlay()
        particles.draw(engine.overlay_rgba)
        kame.draw(engine.overlay_rgba)
        drawing.draw(engine.overlay_rgba)
        composed_at = perf_counter()
        engine.compose(background)
        finished = perf_counter()
        draw_timings.append((composed_at - started) * 1000.0)
        compose_timings.append((finished - composed_at) * 1000.0)
        timings.append((finished - started) * 1000.0)
    timings.sort()
    average = sum(timings) / len(timings)
    p95 = timings[int(len(timings) * 0.95) - 1]
    print(f"preview={output.resolve()}")
    print(f"render_average_ms={average:.3f}")
    print(f"render_p95_ms={p95:.3f}")
    print(f"draw_average_ms={sum(draw_timings) / len(draw_timings):.3f}")
    print(f"compose_average_ms={sum(compose_timings) / len(compose_timings):.3f}")

    flat_engine = EffectEngine(SIZE, bloom_enabled=False)
    flat_engine.overlay_rgba[:] = engine.overlay_rgba
    flat_timings: list[float] = []
    for _ in range(60):
        started = perf_counter()
        flat_engine.compose(background)
        flat_timings.append((perf_counter() - started) * 1000.0)
    print(f"compose_without_bloom_ms={sum(flat_timings) / len(flat_timings):.3f}")


if __name__ == "__main__":
    main()
