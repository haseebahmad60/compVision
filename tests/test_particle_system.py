"""Tests for pre-allocated particle system."""

from __future__ import annotations

from animevision.renderer.particles import ParticleSystem


def test_particle_system_pool_initialization() -> None:
    """Verifies pool is pre-allocated and empty."""
    sys = ParticleSystem(max_particles=10)
    assert len(sys.pool) == 10
    assert all(not p.active for p in sys.pool)


def test_particle_system_spawn_respects_cap() -> None:
    """Spawning beyond capacity is ignored (does not crash or raise)."""
    sys = ParticleSystem(max_particles=5)

    # Spawn 6 particles
    for _ in range(6):
        sys.spawn(x=0.0, y=0.0, vx=1.0, vy=1.0, life=1.0, color=(255, 255, 255), size=5.0)


    active_count = sum(1 for p in sys.pool if p.active)
    assert active_count == 5


def test_particle_system_update_and_expire() -> None:
    """Particles move with velocity and deactivate when lifetime expires."""
    sys = ParticleSystem(max_particles=5)
    sys.spawn(x=10.0, y=20.0, vx=5.0, vy=-10.0, life=1.0, color=(0, 0, 0), size=2.0)

    p = sys.pool[0]
    assert p.active
    assert p.x == 10.0
    assert p.y == 20.0

    # Tick 0.5s
    sys.update(0.5)
    assert p.active
    assert p.x == 12.5
    assert p.y == 15.0
    assert p.life == 0.5

    # Tick another 0.6s -> expires
    sys.update(0.6)
    assert not p.active
    assert p.life <= 0.0
