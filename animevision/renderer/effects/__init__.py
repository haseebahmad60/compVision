"""Visual effects for visual presentation."""

from animevision.renderer.effects.barrier import BarrierEffect
from animevision.renderer.effects.base_effect import BaseEffect
from animevision.renderer.effects.beams import draw_energy_beam
from animevision.renderer.effects.debug_burst import DebugBurstEffect
from animevision.renderer.effects.effect_manager import EffectManager
from animevision.renderer.effects.elastic_web import ElasticWebEffect
from animevision.renderer.effects.explosion import ExplosionEffect
from animevision.renderer.effects.flame import FlameEffect
from animevision.renderer.effects.glows import radial_glow
from animevision.renderer.effects.magic_beam import MagicBeamEffect
from animevision.renderer.effects.particle_trail import ParticleTrailEffect
from animevision.renderer.effects.portal import PortalEffect, RingEffect
from animevision.renderer.effects.web_impact import WebImpactEffect
from animevision.renderer.effects.web_muzzle import WebMuzzleEffect
from animevision.renderer.effects.web_projectile import WebProjectileEffect

__all__ = [
    "BaseEffect",
    "EffectManager",
    "DebugBurstEffect",
    "WebProjectileEffect",
    "WebImpactEffect",
    "WebMuzzleEffect",
    "ElasticWebEffect",
    "PortalEffect",
    "RingEffect",
    "ParticleTrailEffect",
    "draw_energy_beam",
    "radial_glow",
    "ExplosionEffect",
    "FlameEffect",
    "BarrierEffect",
    "MagicBeamEffect",
]
