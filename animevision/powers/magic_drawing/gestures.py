"""Gesture bindings for Magic Drawing."""

from __future__ import annotations

from animevision.gesture.gesture_types import GestureType

__all__ = ["CLEAR_GESTURES", "DRAW_GESTURE", "HOVER_GESTURE"]

DRAW_GESTURE = GestureType.POINT
HOVER_GESTURE = GestureType.PEACE_SIGN
CLEAR_GESTURES = frozenset((GestureType.CLOSED_FIST, GestureType.OPEN_PALM))
