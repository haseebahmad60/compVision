"""Management and lifecycle execution of active visual powers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from animevision.utils.logger import get_logger

if TYPE_CHECKING:
    import numpy as np

    from animevision.powers.base_power import BasePower
    from animevision.powers.power_context import PowerContext
    from animevision.powers.registry import PowerRegistry
    from animevision.vision.hands import HandResult
    from animevision.vision.pose import PoseResult

logger = get_logger(__name__)

__all__ = ["PowerManager"]


class PowerManager:
    """Orchestrates active powers and isolates runtime errors from visual plugins."""

    def __init__(
        self,
        registry: PowerRegistry,
        ctx: PowerContext,
        enabled_names: list[str],
        fault_threshold: int = 3,
    ) -> None:
        """Create the power manager and load configured powers."""
        self._registry = registry
        self._ctx = ctx
        self._fault_threshold = fault_threshold

        self.powers: dict[str, BasePower] = {}
        self.active: BasePower | None = None
        self.failure_counts: dict[str, int] = {}

        exclude = None
        if hasattr(ctx, "config") and ctx.config is not None:
            try:
                cfg_exclude = ctx.config.powers.exclude
                if isinstance(cfg_exclude, list):
                    exclude = cfg_exclude
            except AttributeError:
                pass
        discovered = self._registry.discover(exclude=exclude)
        for name in enabled_names:
            if name in discovered:
                try:
                    power_cls = discovered[name]
                    self.powers[name] = power_cls()
                except Exception as exc:  # noqa: BLE001 — fault-tolerant initialization
                    logger.warning("Failed to initialize power '%s': %s", name, exc)
                    self.failure_counts[name] = 1

        if self.powers:
            # Switch to first enabled power by default
            self.switch(list(self.powers.keys())[0])

    def switch(self, name: str) -> None:
        """Deactivate the current power and setup the target power.

        Args:
            name: Power registry name.
        """
        if name not in self.powers:
            logger.warning("Power '%s' is not enabled or loaded.", name)
            return

        if self.active is not None:
            try:
                self.active.teardown()
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Error during teardown of power '%s': %s",
                    self.active.name,
                    exc,
                )

        self._reset_post_fx()

        self.active = self.powers[name]
        try:
            self.active.setup(self._ctx)
            self.failure_counts[name] = 0
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to setup power '%s': %s", name, exc)
            self.active = None

    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        """Safely advance simulation/state for the active power.

        Args:
            hands: Detected hands.
            pose: Latest pose.
            dt: Elapsed frame time in seconds.
        """
        if self.active is None:
            return

        name = self.active.name
        try:
            self.active.update(hands, pose, dt)
        except Exception as exc:  # noqa: BLE001 — plugin fault isolation
            self.failure_counts[name] = self.failure_counts.get(name, 0) + 1
            logger.warning(
                "Power '%s' failed in update() [failure count: %d]: %s",
                name,
                self.failure_counts[name],
                exc,
            )
            if self.failure_counts[name] >= self._fault_threshold:
                logger.error(
                    "Power '%s' reached fault threshold (%d). Disabling.",
                    name,
                    self._fault_threshold,
                )
                self._reap_active_power()

    def draw(self, overlay_rgba: np.ndarray) -> None:
        """Safely render overlay shapes for the active power.

        Args:
            overlay_rgba: Visual effects canvas.
        """
        if self.active is None:
            return

        name = self.active.name
        try:
            self.active.draw(overlay_rgba)
        except Exception as exc:  # noqa: BLE001 — plugin fault isolation
            self.failure_counts[name] = self.failure_counts.get(name, 0) + 1
            logger.warning(
                "Power '%s' failed in draw() [failure count: %d]: %s",
                name,
                self.failure_counts[name],
                exc,
            )
            if self.failure_counts[name] >= self._fault_threshold:
                logger.error(
                    "Power '%s' reached fault threshold (%d). Disabling.",
                    name,
                    self._fault_threshold,
                )
                self._reap_active_power()

    def _reap_active_power(self) -> None:
        """Tear down and remove the failing active power."""
        if self.active is None:
            return
        name = self.active.name
        try:
            self.active.teardown()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Error tearing down disabled power '%s': %s", name, exc)
        self._reset_post_fx()
        self.powers.pop(name, None)
        self.active = None

        # Auto-switch to next power if available
        if self.powers:
            self.switch(list(self.powers.keys())[0])

    def _reset_post_fx(self) -> None:
        """Prevent a power's persistent render settings leaking into the next one."""
        post_fx = getattr(self._ctx, "post_fx", None)
        if post_fx is not None:
            post_fx.reset_transient()

    def get_screen_offset(self) -> tuple[float, float]:
        """Get the current screen offset from the active power.

        Returns:
            A tuple of (offset_x, offset_y) in pixels.
        """
        if self.active is None:
            return 0.0, 0.0
        try:
            return self.active.get_screen_offset()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Power '%s' failed in get_screen_offset(): %s", self.active.name, exc)
            return 0.0, 0.0
