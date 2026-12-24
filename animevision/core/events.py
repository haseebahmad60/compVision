"""Typed EventBus / publish-subscribe (DESIGN_REVIEW Priority Fix PF4).

Purpose
-------
Decouples cross-cutting consumers (Recorder, HUD, future ``ai/`` narration,
perf alarms) from the engine. Producers publish; subscribers react. The
Director (``app.py``) shrinks because new consumers no longer require edits to
``App.run()``.

Design
------
- **Typed events.** Each ``Event`` subclass carries specific fields; handlers
  subscribe to a single event type. This catches wiring mistakes at the type
  checker level.
- **Synchronous dispatch (v1).** ``publish`` calls handlers inline, in
  subscription order. Threading is a later milestone and is explicitly out of
  scope for v1 (``ARCHITECTURE.md`` §3.3).
- **Fault-tolerant.** A handler that raises logs an error and is skipped; one
  bad subscriber never breaks the publisher (mirrors the plugin fault-isolation
  philosophy in PF6).
- **No MediaPipe / NumPy / cv2 imports here.** This module is dependency-free
  so it can be unit-tested in isolation and imported from anywhere.

This module is part of M0 and is intentionally minimal but real: it is wired
into ``App`` from M1 onward.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from animevision.utils.logger import get_logger

__all__ = [
    "Event",
    "EventBus",
    "CameraDroppedEvent",
    "FrameReadyEvent",
    "GestureDetectedEvent",
    "GestureStartedEvent",
    "GestureActiveEvent",
    "GestureEndedEvent",
    "Handler",
    "StateChangedEvent",
    "StartupEvent",
    "ShutdownEvent",
]

logger = get_logger(__name__)

# A handler is any callable accepting a single Event argument.
Handler = Callable[["Event"], None]


@dataclass(frozen=True)
class Event:
    """Base type for all events.

    Subclasses add their own fields. Frozen so events are immutable and can be
    safely shared between subscribers.
    """


# ---------------------------------------------------------------------------
# Concrete event types known at M0.
# Additional events (TrackingUpdateEvent, FrameReadyEvent, KeyPressedEvent,
# CameraDroppedEvent) are added at M1+. Keeping the M0 set tiny on purpose.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class StartupEvent(Event):
    """Published once when the application has finished starting up."""


@dataclass(frozen=True)
class ShutdownEvent(Event):
    """Published once when the application begins shutdown."""


@dataclass(frozen=True)
class StateChangedEvent(Event):
    """Published by the AppStateMachine on every guarded state transition.

    Attributes:
        old: Previous AppState value name (empty string on the initial entry).
        new: New AppState value name.
    """

    old: str
    new: str


@dataclass(frozen=True)
class FrameReadyEvent(Event):
    """Published after a frame has passed through the M1 frame pipeline."""

    frame_index: int
    timestamp: float
    dt: float


@dataclass(frozen=True)
class CameraDroppedEvent(Event):
    """Published when the active camera returns no frame."""

    reason: str


if TYPE_CHECKING:
    from animevision.gesture.gesture_types import GestureType


@dataclass(frozen=True)
class GestureDetectedEvent(Event):
    """Published when M3 recognizes a gesture for one hand."""

    handedness: str
    gesture: str
    confidence: float
    stable: bool
    frame_count: int


@dataclass(frozen=True)
class GestureStartedEvent(Event):
    """Published when a stable gesture starts on a hand."""

    handedness: str
    gesture: GestureType


@dataclass(frozen=True)
class GestureActiveEvent(Event):
    """Published each frame a stable gesture remains active on a hand."""

    handedness: str
    gesture: GestureType


@dataclass(frozen=True)
class GestureEndedEvent(Event):
    """Published when a stable gesture ends on a hand."""

    handedness: str
    gesture: GestureType


class EventBus:
    """A minimal synchronous publish/subscribe event bus.

    Subscribers register a handler for a specific event type. When an event of
    that type (or a subclass) is published, each matching handler is invoked
    in subscription order.

    Example:
        >>> bus = EventBus()
        >>> received = []
        >>> bus.subscribe(StartupEvent, lambda e: received.append("up"))
        >>> bus.publish(StartupEvent())
        >>> received
        ['up']
    """

    def __init__(self) -> None:
        # Map event type -> list of handlers. We store the exact type the
        # caller subscribed to and match on subclass at publish time so that,
        # e.g., subscribing to ``Event`` catches everything (useful for a
        # debug tap). Keys are types, not strings, for type-safety.
        self._handlers: dict[type[Event], list[Handler]] = {}

    def subscribe(self, event_type: type[Event], handler: Handler) -> None:
        """Register ``handler`` to be called when events of ``event_type`` (or
        subclasses) are published.

        Args:
            event_type: The event class to listen for.
            handler: A callable taking one ``Event`` argument.
        """
        if not isinstance(event_type, type) or not issubclass(event_type, Event):
            raise TypeError(f"event_type must be a subclass of Event, got {event_type!r}")
        if not callable(handler):
            raise TypeError(f"handler must be callable, got {handler!r}")
        self._handlers.setdefault(event_type, []).append(handler)

    def unsubscribe(self, event_type: type[Event], handler: Handler) -> None:
        """Remove a previously registered handler.

        Args:
            event_type: The event class to unsubscribe from.
            handler: The callable handler to remove.
        """
        if event_type in self._handlers:
            try:
                self._handlers[event_type].remove(handler)
            except ValueError:
                pass

    def publish(self, event: Event) -> None:
        """Synchronously dispatch ``event`` to all matching handlers.

        Handlers subscribed to the exact type or any of its parent classes are
        invoked. A handler that raises is logged and skipped; dispatch
        continues to the remaining handlers.
        """
        # Iterate parent types so a subscriber to ``Event`` receives all
        # events. ``type(event).__mro__`` yields the class and all bases.
        for event_type in type(event).__mro__:
            for handler in self._handlers.get(event_type, []):
                try:
                    handler(event)
                except Exception:  # noqa: BLE001 — fault-tolerant dispatch
                    logger.exception(
                        "EventBus handler %r failed for event %r",
                        getattr(handler, "__name__", handler),
                        type(event).__name__,
                    )

    def clear(self) -> None:
        """Remove all subscriptions. Mainly used in tests."""
        self._handlers.clear()

    def subscriber_count(self, event_type: type[Event]) -> int:
        """Return the number of handlers subscribed to ``event_type`` exactly."""
        return len(self._handlers.get(event_type, []))
