"""Generate compact documentation GIFs using the production renderer."""

from __future__ import annotations

import random
from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np
from PIL import Image

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers.kamehameha.power import KamehamehaPower
from animevision.powers.power_context import PowerContext
from animevision.renderer.effect_engine import EffectEngine
from animevision.renderer.effects.web_impact import WebImpactEffect
from animevision.renderer.effects.web_projectile import WebProjectileEffect
from animevision.renderer.particles import ParticleSystem
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult

SIZE = (480, 270)
DT = 1 / 15


def _background() -> np.ndarray:
    frame = np.full((SIZE[1], SIZE[0], 3), (17, 22, 30), dtype=np.uint8)
    for x in range(0, SIZE[0], 40):
        cv2.line(frame, (x, 0), (x, SIZE[1]), (25, 33, 44), 1)
    for y in range(0, SIZE[1], 40):
        cv2.line(frame, (0, y), (SIZE[0], y), (25, 33, 44), 1)
    return frame


def _engine(config: ConfigManager) -> EffectEngine:
    renderer = config.config.renderer
    return EffectEngine(
        SIZE,
        bloom_enabled=True,
        bloom_strength=renderer.bloom_strength,
        bloom_passes=renderer.bloom_passes,
        bloom_downsample=renderer.bloom_downsample,
    )


def _save(frames: list[np.ndarray], path: Path) -> None:
    images = [Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)) for frame in frames]
    path.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        path,
        save_all=True,
        append_images=images[1:],
        duration=67,
        loop=0,
        optimize=True,
        disposal=2,
    )


def _web_frames(config: ConfigManager) -> list[np.ndarray]:
    random.seed(7)
    engine = _engine(config)
    particles = ParticleSystem(350)
    background = _background()
    effects: list = []
    frames: list[np.ndarray] = []

    def impact(x: float, y: float) -> None:
        effects.append(WebImpactEffect(x, y, radius=62.0))

    for index in range(42):
        if index in (1, 22):
            effects.append(
                WebProjectileEffect(
                    68.0,
                    205.0,
                    760.0,
                    -300.0,
                    particles,
                    lifetime=1.0,
                    on_attach=impact,
                    frame_size=SIZE,
                    glow_radius=13,
                    trail_particles=5,
                )
            )
        particles.update(DT)
        for effect in list(effects):
            effect.update(DT)
        effects = [effect for effect in effects if not effect.finished()]
        engine.clear_overlay()
        particles.draw(engine.overlay_rgba)
        for effect in effects:
            effect.draw(engine.overlay_rgba)
        frames.append(engine.compose(background).copy())
    return frames


def _hand(label: str, x: float) -> HandResult:
    landmarks = [Landmark(x=x, y=0.66, z=0.0) for _ in range(21)]
    landmarks[9] = Landmark(x=x, y=0.62, z=0.0)
    return HandResult(landmarks, label, (int(x * SIZE[0]), 190), 1.0, True)


def _kamehameha_frames(config: ConfigManager) -> list[np.ndarray]:
    engine = _engine(config)
    particles = ParticleSystem(350)
    context = PowerContext(
        config=config,
        particles=particles,
        effects=MagicMock(),
        animation=MagicMock(),
        events=EventBus(),
        frame_size=SIZE,
    )
    power = KamehamehaPower()
    power.setup(context)
    background = _background()
    frames: list[np.ndarray] = []
    close = [_hand("Left", 0.43), _hand("Right", 0.57)]
    spread = [_hand("Left", 0.18), _hand("Right", 0.82)]
    for index in range(46):
        hands = close if index < 23 else spread if index == 23 else []
        power.update(hands, None, DT)
        particles.update(DT)
        engine.clear_overlay()
        particles.draw(engine.overlay_rgba)
        power.draw(engine.overlay_rgba)
        frames.append(engine.compose(background).copy())
    return frames


def main() -> None:
    """Generate Web Shooter and Kamehameha documentation loops."""
    config = ConfigManager("config/default.yaml", "config/powers.yaml")
    output = Path("docs/images")
    _save(_web_frames(config), output / "web_shooter.gif")
    _save(_kamehameha_frames(config), output / "kamehameha.gif")


if __name__ == "__main__":
    main()
