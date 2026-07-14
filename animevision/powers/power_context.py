"""Context wrapper containing shared resources for visual powers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from animevision.animation.controller import AnimationController
    from animevision.core.asset_loader import AssetLoader
    from animevision.core.audio import AudioManager
    from animevision.core.config_manager import ConfigManager
    from animevision.core.events import EventBus
    from animevision.renderer.effects.effect_manager import EffectManager
    from animevision.renderer.particles import ParticleSystem
    from animevision.renderer.post_fx_controller import PostFxController

__all__ = ["PowerContext"]


@dataclass
class PowerContext:
    """Holds references to visual engine subsystems for active powers."""

    config: ConfigManager
    particles: ParticleSystem
    effects: EffectManager
    animation: AnimationController
    events: EventBus
    frame_size: tuple[int, int]
    assets: AssetLoader | None = None
    audio: AudioManager | None = None
    post_fx: PostFxController | None = None
