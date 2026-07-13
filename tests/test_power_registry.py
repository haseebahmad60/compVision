"""Tests for PowerRegistry discovery and validation."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from animevision.powers.base_power import BasePower
from animevision.powers.registry import PowerRegistry


def test_power_registry_discovery() -> None:
    """Verifies that PowerRegistry discovers debug_power but excludes private/template folders."""
    registry = PowerRegistry()
    discovered = registry.discover()

    assert "debug_power" in discovered
    assert "base" not in discovered
    assert "_template" not in discovered

    power_cls = discovered["debug_power"]
    assert issubclass(power_cls, BasePower)
    assert power_cls.name == "debug_power"


def test_power_registry_version_filtering() -> None:
    """Verifies that powers requiring min_api newer than the engine are excluded."""
    registry = PowerRegistry()

    class IncompatiblePower(BasePower):
        name = "incompatible"
        min_api = 999  # way in the future

        def update(self, hands, pose, dt):
            pass

    # Mock discover to return this incompatible class
    with patch("importlib.import_module") as mock_import:
        mock_module = MagicMock()
        mock_module.IncompatiblePower = IncompatiblePower
        mock_import.return_value = mock_module

        # Mock iterdir to return a fake directory "incompatible"
        with patch.object(Path, "iterdir") as mock_iterdir:
            fake_path = MagicMock()
            fake_path.is_dir.return_value = True
            fake_path.name = "incompatible"
            (fake_path / "power.py").is_file.return_value = True
            mock_iterdir.return_value = [fake_path]

            discovered = registry.discover()
            assert "incompatible" not in discovered


def test_power_registry_skips_incomplete_directories() -> None:
    """Verifies that an empty power folder is ignored without importing it."""
    registry = PowerRegistry()

    with (
        patch("animevision.powers.registry.importlib.import_module") as mock_import,
        patch.object(Path, "iterdir") as mock_iterdir,
    ):
        fake_path = MagicMock()
        fake_path.is_dir.return_value = True
        fake_path.name = "unfinished_power"
        (fake_path / "power.py").is_file.return_value = False
        mock_iterdir.return_value = [fake_path]

        assert registry.discover() == {}
        mock_import.assert_not_called()
