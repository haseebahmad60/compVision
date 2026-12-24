"""OneEuroFilter implementation for smoothing noisy coordinates."""

from __future__ import annotations

import math

__all__ = ["OneEuroFilter"]


class OneEuroFilter:
    """A speed-biased low-pass filter to smooth noisy values without dynamic lag."""

    def __init__(self, mincutoff: float = 1.0, beta: float = 0.007, dcutoff: float = 1.0) -> None:
        """Initialize the One Euro Filter.

        Args:
            mincutoff: Minimum cutoff frequency (Hz) at zero speed. Lower values reduce jitter.
            beta: Speed coefficient. Higher values reduce lag during fast movements.
            dcutoff: Cutoff frequency (Hz) for the derivative filter.
        """
        self.mincutoff = mincutoff
        self.beta = beta
        self.dcutoff = dcutoff

        self._x_prev: float | None = None
        self._dx_prev: float = 0.0

    def filter(self, value: float, dt: float) -> float:
        """Filter the incoming value.

        Args:
            value: The raw value to filter.
            dt: Time delta in seconds since the last frame.
        """
        if self._x_prev is None:
            self._x_prev = value
            self._dx_prev = 0.0
            return value

        if dt <= 0.0:
            return value

        # Compute velocity (derivative)
        dx = (value - self._x_prev) / dt

        # Filter the velocity
        alpha_d = self._alpha(dt, self.dcutoff)
        dx_filtered = alpha_d * dx + (1.0 - alpha_d) * self._dx_prev
        self._dx_prev = dx_filtered

        # Compute adaptive cutoff frequency based on speed
        cutoff = self.mincutoff + self.beta * abs(dx_filtered)

        # Filter the value
        alpha = self._alpha(dt, cutoff)
        x_filtered = alpha * value + (1.0 - alpha) * self._x_prev
        self._x_prev = x_filtered

        return x_filtered

    def reset(self) -> None:
        """Reset the filter state."""
        self._x_prev = None
        self._dx_prev = 0.0

    @staticmethod
    def _alpha(dt: float, cutoff: float) -> float:
        """Calculate the smoothing factor alpha."""
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)
