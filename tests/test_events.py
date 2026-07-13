"""Tests for the M0 EventBus."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pytest

from animevision.core.events import Event, EventBus, StartupEvent


@dataclass(frozen=True)
class CustomEvent(Event):
    """Concrete event used only by this test module."""

    value: int


def test_publish_calls_subscribers_in_order() -> None:
    """Publishing an event invokes subscribers for that event type."""
    bus = EventBus()
    received: list[int] = []

    bus.subscribe(CustomEvent, lambda event: received.append(event.value))
    bus.subscribe(CustomEvent, lambda event: received.append(event.value + 1))

    bus.publish(CustomEvent(value=7))

    assert received == [7, 8]


def test_subscribing_to_base_event_receives_subclasses() -> None:
    """A subscriber to Event receives all concrete event subclasses."""
    bus = EventBus()
    received: list[str] = []

    bus.subscribe(Event, lambda event: received.append(type(event).__name__))

    bus.publish(StartupEvent())

    assert received == ["StartupEvent"]


def test_subscriber_exception_is_logged_and_dispatch_continues(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One failing subscriber does not prevent later subscribers from running."""
    bus = EventBus()
    received: list[int] = []

    def failing_handler(event: Event) -> None:
        raise RuntimeError("boom")

    bus.subscribe(CustomEvent, failing_handler)
    bus.subscribe(CustomEvent, lambda event: received.append(event.value))

    with caplog.at_level(logging.ERROR):
        bus.publish(CustomEvent(value=3))

    assert received == [3]
    assert "failed for event" in caplog.text


def test_subscribe_rejects_non_event_types() -> None:
    """Only Event subclasses may be subscribed to."""
    bus = EventBus()

    with pytest.raises(TypeError):
        bus.subscribe(str, lambda event: None)  # type: ignore[arg-type]


def test_clear_removes_subscribers() -> None:
    """clear removes all subscriptions from the bus."""
    bus = EventBus()
    bus.subscribe(StartupEvent, lambda event: None)

    assert bus.subscriber_count(StartupEvent) == 1

    bus.clear()

    assert bus.subscriber_count(StartupEvent) == 0
