"""Tests for the OneEuroFilter landmark smoothing utility."""

from __future__ import annotations

import math
import random

from animevision.utils.filters import OneEuroFilter


def test_one_euro_filter_initialization() -> None:
    """Constructor correctly stores parameters and starts empty."""
    filt = OneEuroFilter(mincutoff=1.5, beta=0.01, dcutoff=2.0)
    assert filt.mincutoff == 1.5
    assert filt.beta == 0.01
    assert filt.dcutoff == 2.0
    assert filt._x_prev is None
    assert filt._dx_prev == 0.0


def test_one_euro_filter_first_value_is_returned_unfiltered() -> None:
    """First filtered value matches input because there is no history."""
    filt = OneEuroFilter()
    assert filt.filter(10.5, dt=0.03) == 10.5
    assert filt._x_prev == 10.5
    assert filt._dx_prev == 0.0


def test_one_euro_filter_reduces_jitter() -> None:
    """Standard deviation of filtered values is lower than raw noise."""
    random.seed(42)
    filt = OneEuroFilter(mincutoff=1.0, beta=0.0, dcutoff=1.0)  # pure low-pass filter

    raw_signal = [5.0 + random.normalvariate(0, 0.5) for _ in range(100)]
    filtered_signal = []

    dt = 0.033  # ~30fps
    for val in raw_signal:
        filtered_signal.append(filt.filter(val, dt))

    def mean(lst: list[float]) -> float:
        return sum(lst) / len(lst)

    def std_dev(lst: list[float]) -> float:
        m = mean(lst)
        return math.sqrt(sum((x - m) ** 2 for x in lst) / len(lst))

    raw_std = std_dev(raw_signal)
    filtered_std = std_dev(filtered_signal[10:])  # exclude initial convergence

    assert filtered_std < raw_std * 0.5


def test_one_euro_filter_reset() -> None:
    """Resetting the filter clears history so next input is treated as first."""
    filt = OneEuroFilter()
    filt.filter(5.0, dt=0.03)
    filt.filter(5.5, dt=0.03)
    assert filt._x_prev is not None

    filt.reset()
    assert filt._x_prev is None
    assert filt._dx_prev == 0.0

    assert filt.filter(12.0, dt=0.03) == 12.0
