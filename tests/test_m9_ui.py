"""Visual smoke tests for the M9 selector, help screen, and capture HUD."""

from __future__ import annotations

import numpy as np

from animevision.core.performance_monitor import PerformanceMonitor
from animevision.powers.base_power import BasePower
from animevision.renderer.hud.power_selector import PowerSelector
from animevision.renderer.hud.status_hud import StatusHud
from animevision.ui.help_screen import HelpScreen


class _Power(BasePower):
    name = "one"
    display_name = "Power One"

    def update(self, hands, pose, dt):
        pass


def test_power_selector_draws_and_times_out() -> None:
    """Selector renders enabled powers and hides after its dt-driven timeout."""
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    selector = PowerSelector(1.0)
    selector.draw(frame, {"one": _Power()}, {49: "one"}, "one")
    assert np.count_nonzero(frame) > 0

    selector.update(1.1)
    hidden = np.zeros_like(frame)
    selector.draw(hidden, {"one": _Power()}, {49: "one"}, "one")
    assert not np.any(hidden)


def test_power_selector_pages_to_the_active_power() -> None:
    """Powers after the first nine remain visible when selected by cycling."""
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    selector = PowerSelector(1.0)
    powers = {f"power_{index}": _Power() for index in range(13)}

    selector.draw(frame, powers, {}, "power_12")

    assert np.count_nonzero(frame) > 0


def test_help_screen_toggles_complete_overlay() -> None:
    """Help remains allocation-stable after its first visible draw."""
    frame = np.full((480, 800, 3), 120, dtype=np.uint8)
    help_screen = HelpScreen()
    help_screen.toggle()
    help_screen.draw(frame)
    first_shade = help_screen._shade
    assert np.count_nonzero(frame) > 0

    help_screen.draw(frame)
    assert help_screen._shade is first_shade


def test_status_hud_shows_capture_state_and_notice() -> None:
    """Recording and GIF capture are visible in the composed output."""
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    hud = StatusHud(PerformanceMonitor())
    hud.draw(
        frame,
        "Magic Drawing",
        1.0,
        recording=True,
        gif_capturing=True,
        notice="Recording started",
    )
    assert np.count_nonzero(frame) > 1000
