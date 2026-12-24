"""Unit tests for Water Dragon gestures, state machine, and visual rendering."""

from __future__ import annotations

import tracemalloc
from unittest.mock import MagicMock

import numpy as np

from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers.power_context import PowerContext
from animevision.powers.water_dragon.gestures import classify_water_dragon
from animevision.powers.water_dragon.power import WaterDragonPower
from animevision.powers.water_wheel.power import WaterState
from animevision.renderer.particles import ParticleSystem
from animevision.vision.base_tracker import Landmark
from animevision.vision.hands import HandResult
from animevision.vision.pose import PoseResult


def _context() -> PowerContext:
    return PowerContext(
        config=ConfigManager("config/default.yaml", "config/powers.yaml"),
        particles=ParticleSystem(200),
        effects=MagicMock(),
        animation=MagicMock(),
        events=EventBus(),
        frame_size=(1280, 720),
    )


def _mock_hands(wrist_dist: float) -> list[HandResult]:
    # Left hand placed at wrist_dist left of shoulders midpoint (0.5, 0.4)
    # Right hand placed at wrist_dist right of shoulders midpoint (0.5, 0.4)
    lx = 0.5 - wrist_dist
    rx = 0.5 + wrist_dist
    hl = HandResult(
        handedness="Left",
        landmarks=[
            Landmark(lx, 0.4, 0.0) for _ in range(21)
        ],
        wrist_pixel=(int(lx * 1280), int(0.4 * 720)),
        detected=True,
        confidence=0.85,
    )
    hr = HandResult(
        handedness="Right",
        landmarks=[
            Landmark(rx, 0.4, 0.0) for _ in range(21)
        ],
        wrist_pixel=(int(rx * 1280), int(0.4 * 720)),
        detected=True,
        confidence=0.85,
    )
    return [hl, hr]


def _mock_pose(wrist_dist: float = 0.1) -> PoseResult:
    landmarks = [Landmark(0.5, 0.4, 0.9) for _ in range(33)]
    # Shoulders (11, 12)
    landmarks[11] = Landmark(0.42, 0.40, 0.9)
    landmarks[12] = Landmark(0.58, 0.40, 0.9)
    # Wrists (15, 16) - matches hands position
    landmarks[15] = Landmark(0.5 - wrist_dist, 0.4, 0.9)
    landmarks[16] = Landmark(0.5 + wrist_dist, 0.4, 0.9)
    return PoseResult(landmarks=landmarks, detected=True)


def test_water_dragon_gesture_classification() -> None:
    """classify_water_dragon registers a push claim if speed and distance thresholds are exceeded."""
    cfg = {
        "trigger_wrist_shoulder_dist": 0.25,
        "trigger_push_speed_threshold": 1.8,
        "priority": 2,
        "exclusive_group": "two_hand_cast",
        "cooldown_key": "water_cast",
    }

    # 1. Stationary hands close to chest (prev_dist = 0.1, current = 0.1) -> should be None
    pose1 = _mock_pose(0.1)
    claim, dist, direction = classify_water_dragon(_mock_hands(0.1), pose1, 0.05, 0.1, cfg)
    assert claim is None
    assert dist < 0.25
    assert direction is None

    # 2. Slow movement outward (prev_dist = 0.1, current = 0.15, dt = 0.05) -> speed = 1.0 < 1.8
    pose2 = _mock_pose(0.15)
    claim, dist, direction = classify_water_dragon(_mock_hands(0.15), pose2, 0.05, 0.1, cfg)
    assert claim is None

    # 3. Rapid push forward (prev_dist = 0.1, current = 0.35, dt = 0.05) -> speed = 5.0 >= 1.8
    # current_dist = 0.35 > trigger_wrist_shoulder_dist (0.25)
    pose3 = _mock_pose(0.35)
    claim, dist, direction = classify_water_dragon(_mock_hands(0.35), pose3, 0.05, 0.1, cfg)
    assert claim is not None
    assert claim.action == "water_dragon"
    assert claim.confidence > 0.4
    assert direction is not None
    assert direction[0] > 0.9  # Direction x should be pointing outwards (rightward)


def test_water_dragon_state_transitions() -> None:
    """WaterDragonPower updates correctly along idle, charging, active, and recovery phases."""
    power = WaterDragonPower()
    power.setup(_context())
    assert power.state is WaterState.IDLE

    # 1. Hands close to chest -> Transition to CHARGING
    power.update(_mock_hands(0.1), _mock_pose(0.1), 0.05)
    assert power.state is WaterState.CHARGING

    # 2. Push slowly -> stay charging
    power.update(_mock_hands(0.12), _mock_pose(0.12), 0.05)
    assert power.state is WaterState.CHARGING

    # 3. Rapid push forward -> transition to STRIKING
    power.update(_mock_hands(0.32), _mock_pose(0.32), 0.05)
    assert power.state is WaterState.STRIKING

    # 4. Stay striking
    power.update(_mock_hands(0.32), _mock_pose(0.32), 0.40)
    assert power.state is WaterState.STRIKING

    # 5. Strike completes (past strike_duration = 1.0s) -> transition to RECOVER
    power.update(_mock_hands(0.32), _mock_pose(0.32), 0.60)
    assert power.state is WaterState.RECOVER

    # 6. Recover completes -> IDLE
    power.update(_mock_hands(0.32), _mock_pose(0.32), 0.60)
    assert power.state is WaterState.IDLE


def test_water_dragon_buffer_stability_and_bounds() -> None:
    """Undulating spline points buffer identity remains stable and geometry stays bounded."""
    power = WaterDragonPower()
    power.setup(_context())

    power.update(_mock_hands(0.1), _mock_pose(0.1), 0.05)   # Charging
    power.update(_mock_hands(0.32), _mock_pose(0.32), 0.05)  # Striking

    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)
    assert power._visuals is not None
    buffer_id = id(power._visuals._point_buffer)

    power.draw(overlay)
    assert id(power._visuals._point_buffer) == buffer_id

    # Paint identity check again
    power.draw(overlay)
    assert id(power._visuals._point_buffer) == buffer_id

    painted = np.count_nonzero(overlay[:, :, 3])
    assert 500 < painted < (overlay.shape[0] * overlay.shape[1] // 4)


def test_water_dragon_memory_soak() -> None:
    """Verify that execution loop memory remains stable after initial warm-up."""
    tracemalloc.start()

    power = WaterDragonPower()
    ctx = _context()
    power.setup(ctx)
    overlay = np.zeros((720, 1280, 4), dtype=np.uint8)

    # Initial warm-up iterations (forces transitions to strike)
    power.update(_mock_hands(0.1), _mock_pose(0.1), 0.03)
    power.update(_mock_hands(0.12), _mock_pose(0.12), 0.03)
    power.update(_mock_hands(0.35), _mock_pose(0.35), 0.03)
    for _ in range(10):
        power.update(_mock_hands(0.35), _mock_pose(0.35), 0.03)
        power.draw(overlay)

    # Take baseline snapshot
    snapshot1 = tracemalloc.take_snapshot()

    # Soak run (100 frames)
    for _ in range(100):
        power.update(_mock_hands(0.35), _mock_pose(0.35), 0.03)
        power.draw(overlay)

    snapshot2 = tracemalloc.take_snapshot()
    tracemalloc.stop()

    # Compare snapshot difference
    stats = snapshot2.compare_to(snapshot1, "lineno")
    total_diff = sum(stat.size_diff for stat in stats)

    # Memory variation must remain strictly below 2.0 MB
    assert total_diff < 2 * 1024 * 1024
