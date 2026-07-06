"""Tests for the M0 AppStateMachine."""

from __future__ import annotations

from animevision.core.app_state import AppState, AppStateMachine
from animevision.core.events import EventBus, StateChangedEvent


def test_starts_in_startup() -> None:
    """The application FSM starts in STARTUP."""
    fsm = AppStateMachine(EventBus())

    assert fsm.state is AppState.STARTUP


def test_valid_transitions_publish_state_changed_events() -> None:
    """Legal transitions update state and publish StateChangedEvent."""
    bus = EventBus()
    fsm = AppStateMachine(bus)
    transitions: list[tuple[str, str]] = []

    bus.subscribe(
        StateChangedEvent,
        lambda event: transitions.append((event.old, event.new)),
    )

    assert fsm.transition(AppState.RUNNING) is True
    assert fsm.transition(AppState.SHUTTING_DOWN) is True

    assert fsm.state is AppState.SHUTTING_DOWN
    assert transitions == [
        ("STARTUP", "RUNNING"),
        ("RUNNING", "SHUTTING_DOWN"),
    ]


def test_illegal_transition_returns_false_and_keeps_state() -> None:
    """Illegal transitions are rejected without mutating the current state."""
    fsm = AppStateMachine(EventBus())

    assert fsm.transition(AppState.SHUTTING_DOWN) is False

    assert fsm.state is AppState.STARTUP


def test_guard_can_veto_transition() -> None:
    """A guard returning False prevents the target transition."""
    fsm = AppStateMachine(EventBus())
    fsm.set_guard(AppState.RUNNING, lambda: False)

    assert fsm.transition(AppState.RUNNING) is False

    assert fsm.state is AppState.STARTUP


def test_can_reports_allowed_actions() -> None:
    """can exposes simple lifecycle action checks for callers."""
    fsm = AppStateMachine(EventBus())

    assert fsm.can("start") is True
    assert fsm.can("shutdown") is False
    assert fsm.can("unknown") is False

    fsm.transition(AppState.RUNNING)

    assert fsm.can("start") is False
    assert fsm.can("shutdown") is True
