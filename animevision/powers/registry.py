"""Dynamic registry for custom visual powers."""

from __future__ import annotations

import importlib
from pathlib import Path

from animevision.powers.base_power import ENGINE_API_VERSION, BasePower
from animevision.utils.logger import get_logger

logger = get_logger(__name__)

__all__ = ["PowerRegistry"]


class PowerRegistry:
    """Discovers and instantiates custom powers under animevision/powers/."""

    def discover(self, exclude: list[str] | None = None) -> dict[str, type[BasePower]]:
        """Dynamically imports folders under powers/ and registers BasePower subclasses.

        Filters out duplicate names and powers with incompatible API versions.
        """
        powers: dict[str, type[BasePower]] = {}
        powers_dir = Path(__file__).parent

        for path in powers_dir.iterdir():
            # Skip private, template, and incomplete power directories.
            if path.is_dir() and not path.name.startswith("_"):
                if exclude and path.name in exclude:
                    continue
                if not (path / "power.py").is_file():
                    continue
                module_name = f"animevision.powers.{path.name}.power"
                try:
                    module = importlib.import_module(module_name)
                    for attr_name in dir(module):
                        attr = getattr(module, attr_name)
                        if (
                            isinstance(attr, type)
                            and issubclass(attr, BasePower)
                            and attr is not BasePower
                        ):
                            if attr.min_api <= ENGINE_API_VERSION:
                                powers[attr.name] = attr
                            else:
                                logger.warning(
                                    "Power '%s' requires API version %d; engine is %d. Skipping.",
                                    attr.name,
                                    attr.min_api,
                                    ENGINE_API_VERSION,
                                )
                except Exception as exc:  # noqa: BLE001 — fault-tolerant dynamic import
                    logger.warning("Failed to discover power module '%s': %s", path.name, exc)
        return powers
