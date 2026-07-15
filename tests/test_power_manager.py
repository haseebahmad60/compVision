"""Tests for PowerManager orchestration and fault isolation."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from animevision.core.power_manager import PowerManager
from animevision.powers.base_power import BasePower
from animevision.powers.power_context import PowerContext
from animevision.powers.registry import PowerRegistry


class MockPowerA(BasePower):
    name = "power_a"
    display_name = "Power A"

    def __init__(self) -> None:
        super().__init__()
        self.setup_called = False
        self.teardown_called = False
        self.update_called = 0
        self.draw_called = 0

    def setup(self, ctx: PowerContext) -> None:
        super().setup(ctx)
        self.setup_called = True

    def teardown(self) -> None:
        super().teardown()
        self.teardown_called = True

    def update(self, hands, pose, dt):
        self.update_called += 1

    def draw(self, overlay_rgba):
        self.draw_called += 1


class MockPowerB(BasePower):
    name = "power_b"
    display_name = "Power B"

    def update(self, hands, pose, dt):
        pass


class CrashingPower(BasePower):
    name = "crashing_power"
    display_name = "Crashing Power"

    def update(self, hands, pose, dt):
        raise RuntimeError("Crash in update")


def test_power_manager_lifecycle_and_switching() -> None:
    """PowerManager correctly manages setup/teardown and active switching."""
    registry = MagicMock(spec=PowerRegistry)
    registry.discover.return_value = {
        "power_a": MockPowerA,
        "power_b": MockPowerB,
    }

    ctx = MagicMock(spec=PowerContext)
    manager = PowerManager(registry, ctx, ["power_a", "power_b"])

    # Switches to first power by default
    assert manager.active is not None
    assert manager.active.name == "power_a"
    power_a = manager.active
    assert power_a.setup_called

    # Update and draw
    manager.update([], None, 0.033)
    assert power_a.update_called == 1

    canvas = np.zeros((4, 4, 4), dtype=np.uint8)
    manager.draw(canvas)
    assert power_a.draw_called == 1

    # Switch to power_b
    manager.switch("power_b")
    assert power_a.teardown_called
    assert manager.active is not None
    assert manager.active.name == "power_b"


def test_power_manager_fault_isolation() -> None:
    """PowerManager reaps a failing power after 3 crashes and switches to alternative."""
    registry = MagicMock(spec=PowerRegistry)
    registry.discover.return_value = {
        "crashing_power": CrashingPower,
        "power_b": MockPowerB,
    }

    ctx = MagicMock(spec=PowerContext)
    manager = PowerManager(registry, ctx, ["crashing_power", "power_b"], fault_threshold=3)

    assert manager.active is not None
    assert manager.active.name == "crashing_power"

    # 1. First crash
    manager.update([], None, 0.033)
    assert manager.active.name == "crashing_power"
    assert manager.failure_counts["crashing_power"] == 1

    # 2. Second crash
    manager.update([], None, 0.033)
    assert manager.active.name == "crashing_power"
    assert manager.failure_counts["crashing_power"] == 2

    # 3. Third crash -> reaps crashing_power and switches to power_b
    manager.update([], None, 0.033)
    assert manager.active is not None
    assert manager.active.name == "power_b"
    assert "crashing_power" not in manager.powers


def test_power_manager_resets_post_fx_when_switching() -> None:
    """Persistent trails and grading cannot leak from one power into another."""
    registry = MagicMock(spec=PowerRegistry)
    registry.discover.return_value = {"power_a": MockPowerA, "power_b": MockPowerB}
    post_fx = MagicMock()
    ctx = MagicMock(spec=PowerContext)
    ctx.post_fx = post_fx
    manager = PowerManager(registry, ctx, ["power_a", "power_b"])
    post_fx.reset_transient.reset_mock()

    manager.switch("power_b")

    post_fx.reset_transient.assert_called_once_with()
