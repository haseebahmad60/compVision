"""Tests for SpiderWebPower and WebProjectileEffect.

All HandResult instances here mirror the *real* HandResult dataclass from
animevision/vision/hands.py:

    @dataclass
    class HandResult:
        landmarks: list[Landmark]
        handedness: str
        wrist_pixel: tuple[int, int]
        confidence: float
        detected: bool

There is NO index_fingertip_pixel field.  The SpiderWebPower derives the
index fingertip pixel from landmarks[8] via landmark_to_pixel().
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np

from animevision.core.events import EventBus, GestureEndedEvent, GestureStartedEvent
from animevision.gesture.gesture_types import GestureType
from animevision.powers.power_context import PowerContext
from animevision.powers.spiderman_web.power import SpiderWebPower
from animevision.renderer.effects.effect_manager import EffectManager
from animevision.renderer.effects.elastic_web import ElasticWebEffect
from animevision.renderer.effects.web_impact import WebImpactEffect
from animevision.renderer.effects.web_muzzle import WebMuzzleEffect
from animevision.renderer.effects.web_projectile import WebProjectileEffect
from animevision.renderer.particles import ParticleSystem
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_landmarks(n: int = 21) -> list[Landmark]:
    """Create ``n`` landmarks in a single line so distances are nonzero."""
    return [Landmark(x=i * 0.05, y=i * 0.01, z=0.0) for i in range(n)]


def _make_hand_result(
    handedness: str = "Right",
    wrist_x: float = 0.1,
    wrist_y: float = 0.8,
    index_tip_x: float = 0.5,
    index_tip_y: float = 0.3,
) -> HandResult:
    """Build a realistic HandResult.

    Landmark 0 = wrist, landmark 8 = index fingertip (normalised coords).
    wrist_pixel is the pre-computed pixel for landmark 0 at 1280×720.
    """
    landmarks = _make_landmarks(21)
    # Overwrite landmark 0 (wrist) and landmark 8 (index tip) to known values
    landmarks[0] = Landmark(x=wrist_x, y=wrist_y, z=0.0)
    landmarks[8] = Landmark(x=index_tip_x, y=index_tip_y, z=0.0)

    wrist_pixel = (round(wrist_x * 1279), round(wrist_y * 719))

    return HandResult(
        landmarks=landmarks,
        handedness=handedness,
        wrist_pixel=wrist_pixel,
        confidence=0.95,
        detected=True,
    )


def _make_ctx(bus: EventBus) -> PowerContext:
    particles = MagicMock(spec=ParticleSystem)
    effects = MagicMock(spec=EffectManager)
    return PowerContext(
        config=MagicMock(),
        particles=particles,
        effects=effects,
        animation=MagicMock(),
        events=bus,
        frame_size=(1280, 720),
    )


# ---------------------------------------------------------------------------
# Regression: update() must not crash with real HandResult
# ---------------------------------------------------------------------------


def test_spiderman_web_update_with_real_hand_result() -> None:
    """Regression: SpiderWebPower.update() does not raise with real HandResult shape."""
    bus = EventBus()
    ctx = _make_ctx(bus)
    power = SpiderWebPower()
    power.setup(ctx)

    hand = _make_hand_result()
    # Must not raise AttributeError or any other exception
    power.update([hand], None, 0.033)

    # Cache should now hold wrist and fingertip pixel coords
    assert "Right" in power._cached_hands
    wrist, tip = power._cached_hands["Right"]
    # wrist_pixel from HandResult
    assert wrist == (round(0.1 * 1279), round(0.8 * 719))
    # tip pixel derived from landmarks[8] at 1280×720
    assert tip == (round(0.5 * 1279), round(0.3 * 719))

    power.teardown()


# ---------------------------------------------------------------------------
# Core fire-on-POINT / cooldown behaviour
# ---------------------------------------------------------------------------


def test_spiderman_web_power_trigger_and_cooldown() -> None:
    """SpiderWebPower fires on POINT gesture event, respects cooldown, and spawns effect."""
    bus = EventBus()
    ctx = _make_ctx(bus)
    power = SpiderWebPower()
    power.setup(ctx)

    hand = _make_hand_result()
    power.update([hand], None, 0.033)

    # Fire GestureStartedEvent(POINT)
    event = GestureStartedEvent(handedness="Right", gesture=GestureType.POINT)
    bus.publish(event)

    # Verify effect was spawned
    assert ctx.effects.spawn.call_count == 2  # type: ignore[attr-defined]
    assert power.cooldown_fraction() < 1.0

    # Fire again immediately -> ignored due to cooldown
    bus.publish(event)
    assert ctx.effects.spawn.call_count == 2  # type: ignore[attr-defined]

    # Tick cooldown past 0.5 s
    power.update([hand], None, 0.6)
    assert power.cooldown_fraction() == 1.0

    # Reset to IDLE via gesture-end
    end_event = GestureEndedEvent(handedness="Right", gesture=GestureType.POINT)
    bus.publish(end_event)

    # Fire again -> second projectile
    bus.publish(event)
    assert ctx.effects.spawn.call_count == 4  # type: ignore[attr-defined]

    power.teardown()


# ---------------------------------------------------------------------------
# Projectile physics
# ---------------------------------------------------------------------------


def test_web_projectile_simulation_and_cleanup() -> None:
    """WebProjectileEffect updates position, spawns particles, and reports finished on lifetime expiry."""
    particles = MagicMock(spec=ParticleSystem)
    projectile = WebProjectileEffect(
        x=100.0,
        y=100.0,
        vx=1000.0,
        vy=0.0,
        particle_system=particles,
        lifetime=1.0,
    )

    assert not projectile.finished()
    projectile.update(0.1)
    assert projectile.x == 200.0
    assert projectile.y == 100.0
    assert not projectile.finished()
    assert particles.spawn.call_count > 0

    projectile.update(1.0)
    assert projectile.finished()


def test_web_projectile_offscreen_cleanup() -> None:
    """WebProjectileEffect is cleaned up if it goes off-screen."""
    particles = MagicMock(spec=ParticleSystem)
    projectile = WebProjectileEffect(
        x=100.0,
        y=100.0,
        vx=1000.0,
        vy=0.0,
        particle_system=particles,
        lifetime=5.0,
    )
    # 1.5 s × 1000 px/s → x = 1600, which is off the 1280-wide screen
    projectile.update(1.5)
    assert projectile.finished()


def test_web_projectile_drawing() -> None:
    """WebProjectileEffect renders non-zero pixels on the RGBA overlay canvas."""
    particles = MagicMock(spec=ParticleSystem)
    projectile = WebProjectileEffect(
        x=50.0,
        y=50.0,
        vx=0.0,
        vy=0.0,
        particle_system=particles,
        lifetime=1.0,
    )
    canvas = np.zeros((100, 100, 4), dtype=np.uint8)
    projectile.draw(canvas)
    assert np.any(canvas[50, 50] > 0)
    assert canvas[50, 50, 0] == 255
    assert canvas[50, 50, 1] == 255
    assert canvas[50, 50, 2] == 255


def test_web_impact_burst_draws_and_fades() -> None:
    """WebImpactEffect draws a sticky splash and finishes after its lifetime."""
    impact = WebImpactEffect(x=60.0, y=60.0, radius=40.0, lifetime=0.2)
    canvas = np.zeros((140, 140, 4), dtype=np.uint8)

    impact.draw(canvas)
    assert np.any(canvas[:, :, 3] > 0)

    impact.update(0.25)
    assert impact.finished()


def test_web_muzzle_draws_and_expires() -> None:
    """WebMuzzleEffect produces a directional flash with a short lifetime."""
    muzzle = WebMuzzleEffect((60.0, 60.0), (1.0, 0.0), radius=30.0, lifetime=0.15)
    canvas = np.zeros((120, 120, 4), dtype=np.uint8)

    muzzle.draw(canvas)
    assert np.any(canvas[:, :, 3] > 0)
    assert np.any(canvas[50:70, 60:100, 3] > 0)

    muzzle.update(0.2)
    assert muzzle.finished()


# ---------------------------------------------------------------------------
# Attachment / pull state machine
# ---------------------------------------------------------------------------


def test_spiderman_web_attachment_and_pull() -> None:
    """SpiderWebPower transitions to ATTACHED on attach callback and PULLING when hand moves away."""
    bus = EventBus()
    ctx = _make_ctx(bus)
    power = SpiderWebPower()
    power.setup(ctx)

    # wrist at ~(128, 575), index tip at ~(640, 215) in pixels
    hand = _make_hand_result(wrist_x=0.1, wrist_y=0.8, index_tip_x=0.5, index_tip_y=0.3)
    power.update([hand], None, 0.033)

    # Start gesture
    event = GestureStartedEvent(handedness="Right", gesture=GestureType.POINT)
    bus.publish(event)
    assert power._state == "FLYING"

    # Simulate attach callback
    power._on_attach(1280.0, 360.0)
    assert power._state == "ATTACHED"
    # muzzle + projectile + impact burst + elastic web = 4 spawns
    assert ctx.effects.spawn.call_count == 4  # type: ignore[attr-defined]

    # Pull hand far away: move index tip to near-wrist area → large distance change
    far_hand = _make_hand_result(wrist_x=0.02, wrist_y=0.8, index_tip_x=0.03, index_tip_y=0.3)
    power.update([far_hand], None, 0.033)
    # Distance increased > 80 px; state should flip to PULLING
    assert power._state == "PULLING"

    # Move hand closer again
    power.update([hand], None, 0.033)
    assert power._state == "ATTACHED"

    # Release
    end_event = GestureEndedEvent(handedness="Right", gesture=GestureType.POINT)
    bus.publish(end_event)
    assert power._state == "IDLE"
    assert power._active_web is None

    power.teardown()


# ---------------------------------------------------------------------------
# Elastic web drawing / snap
# ---------------------------------------------------------------------------


def test_elastic_web_effect_drawing_and_snapping() -> None:
    """ElasticWebEffect draws line, handles tension particles, and snaps back to anchor."""
    particles = MagicMock(spec=ParticleSystem)
    get_hand_pos = MagicMock(return_value=(200.0, 200.0))

    effect = ElasticWebEffect(
        anchor_x=100.0,
        anchor_y=100.0,
        get_hand_pos_fn=get_hand_pos,
        particle_system=particles,
    )

    # No tension → no strain particles
    effect.set_tension(0.0)
    effect.update(0.033)
    assert particles.spawn.call_count == 0

    # High tension → strain particles
    effect.set_tension(1.0)
    with patch("random.random", return_value=0.0):
        effect.update(0.033)
    assert particles.spawn.call_count > 0

    # Drawing
    canvas = np.zeros((300, 300, 4), dtype=np.uint8)
    effect.draw(canvas)
    assert np.any(canvas[100, 100] > 0)
    assert np.any(canvas[200, 200] > 0)

    # Snap and finish
    effect.snap()
    assert not effect.finished()
    effect.update(0.25)
    assert effect.finished()


# ---------------------------------------------------------------------------
# Swing physics & shake
# ---------------------------------------------------------------------------


def test_spiderman_web_swing_physics_and_shake() -> None:
    """SpiderWebPower correctly updates spring offset, handles camera shake, and decays."""
    bus = EventBus()
    ctx = _make_ctx(bus)
    power = SpiderWebPower()
    power.setup(ctx)

    # Offset initially zero
    ox, oy = power.get_screen_offset()
    assert ox == 0.0
    assert oy == 0.0

    hand = _make_hand_result(wrist_x=0.1, wrist_y=0.8, index_tip_x=0.5, index_tip_y=0.3)
    power.update([hand], None, 0.033)

    # Fire
    event = GestureStartedEvent(handedness="Right", gesture=GestureType.POINT)
    bus.publish(event)

    # Attach → initial jolt
    power._on_attach(1280.0, 360.0)
    assert power._shake_intensity == 8.0

    # Move fingertip
    moved_hand = _make_hand_result(wrist_x=0.1, wrist_y=0.8, index_tip_x=0.55, index_tip_y=0.32)
    with patch("random.uniform", return_value=0.0):
        power.update([moved_hand], None, 0.1)
        ox, oy = power.get_screen_offset()
        assert ox != 0.0 or oy != 0.0

    # Release → snap-back shake
    end_event = GestureEndedEvent(handedness="Right", gesture=GestureType.POINT)
    bus.publish(end_event)
    assert power._state == "IDLE"
    assert power._shake_intensity == 15.0

    # Tick to decay shake
    power.update([hand], None, 0.5)
    assert power._shake_intensity == 0.0

    # Offsets decay to zero
    with patch("random.uniform", return_value=0.0):
        power.update([hand], None, 1.0)
        ox, oy = power.get_screen_offset()
        assert ox == 0.0
        assert oy == 0.0

    power.teardown()


# ---------------------------------------------------------------------------
# Debug fire (W-key fallback)
# ---------------------------------------------------------------------------


def test_fire_debug_spawns_projectile() -> None:
    """SpiderWebPower.fire_debug() launches a projectile in the given direction."""
    bus = EventBus()
    ctx = _make_ctx(bus)
    power = SpiderWebPower()
    power.setup(ctx)

    # fire toward right edge
    power.fire_debug(origin=(640.0, 360.0), direction=(1.0, 0.0))

    assert ctx.effects.spawn.call_count == 2  # type: ignore[attr-defined]
    assert power._state == "FLYING"
    assert power.cooldown_fraction() < 1.0

    # Second immediate fire → blocked by cooldown
    power.fire_debug(origin=(640.0, 360.0), direction=(1.0, 0.0))
    assert ctx.effects.spawn.call_count == 2  # type: ignore[attr-defined]

    power.teardown()


def test_web_visual_polish_config() -> None:
    """Verify that WebProjectileEffect and ElasticWebEffect accept and store visual polish config parameters."""
    particles = MagicMock(spec=ParticleSystem)

    # WebProjectileEffect config check
    proj = WebProjectileEffect(
        x=100.0,
        y=100.0,
        vx=1000.0,
        vy=0.0,
        particle_system=particles,
        lifetime=1.5,
        glow_radius=20,
        trail_particles=8,
    )
    assert proj._glow_radius == 20
    assert proj._trail_particles == 8

    # ElasticWebEffect config check
    get_hand_pos = MagicMock(return_value=(200.0, 200.0))
    elastic = ElasticWebEffect(
        anchor_x=100.0,
        anchor_y=100.0,
        get_hand_pos_fn=get_hand_pos,
        particle_system=particles,
        strand_count=5,
        thickness=4,
    )
    assert elastic._strand_count == 5
    assert elastic._thickness == 4
