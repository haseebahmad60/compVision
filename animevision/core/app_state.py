"""Application-level Finite State Machine (DESIGN_REVIEW Priority Fix PF5).

Purpose
-------
Replaces a growing matrix of boolean flags (``debug_on``, ``recording``,
``paused``...) with explicit, guarded, observable state transitions. Each
transition publishes a ``StateChangedEvent`` on the EventBus so the HUD /
Recorder can react without being called directly.

M0 scope
--------
Only the states needed at M0 are present: ``STARTUP``, ``RUNNING``, and
``SHUTTING_DOWN``. ``PAUSED``, ``DEBUG_OVERLAY``, and ``RECORDING`` are added
at M1+ as orthogonal flags composed onto ``RUNNING``. The transition table is
unit-tested (``tests/test_app_state.py``).
"""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum, auto

from animevision.core.events import EventBus, StateChangedEvent
from animevision.utils.logger import get_logger

__all__ = ["AppState", "AppStateMachine"]

logger = get_logger(__name__)


class AppState(Enum):
    """Top-level application states.

    Orthogonal concerns (DEBUG_OVERLAY, RECORDING) are introduced at M1+ as
    separate flags composed onto ``RUNNING`` rather than distinct states here.
    """

    STARTUP = auto()
    RUNNING = auto()
    SHUTTING_DOWN = auto()


# Legal transitions: from-state -> set of allowed to-states.
# Any transition not in this table is rejected by ``transition()``.
_LEGAL_TRANSITIONS: dict[AppState, frozenset[AppState]] = {
    AppState.STARTUP: frozenset({AppState.RUNNING}),
    AppState.RUNNING: frozenset({AppState.SHUTTING_DOWN}),
    AppState.SHUTTING_DOWN: frozenset(),  # terminal
}


class AppStateMachine:
    """A guarded, observable state machine for the application lifecycle.

    The machine starts in ``STARTUP``. Each successful transition publishes a
    ``StateChangedEvent`` on the supplied EventBus and returns ``True``.
    Illegal transitions are logged and return ``False`` (never raise).

    Example:
        >>> bus = EventBus()
        >>> fsm = AppStateMachine(bus)
        >>> fsm.state is AppState.STARTUP
        True
        >>> fsm.transition(AppState.RUNNING)
        True
        >>> fsm.state is AppState.RUNNING
        True
    """

    def __init__(self, bus: EventBus) -> None:
        self._bus = bus
        self._state: AppState = AppState.STARTUP
        # Guards per target state; optional. A guard returns False to veto.
        self._guards: dict[AppState, Callable[[], bool] | None] = {}

    # ------------------------------------------------------------------ API

    @property
    def state(self) -> AppState:
        """The current application state."""
        return self._state

    def transition(self, target: AppState) -> bool:
        """Attempt to move from the current state to ``target``.

        Args:
            target: The desired new state.

        Returns:
            True if the transition was applied, False if it was rejected
            (either illegal per the table, or vetoed by a registered guard).

        Raises:
            Never — failures are logged and return False so the caller can
            decide how to surface them (e.g. in the HUD).
        """
        allowed = _LEGAL_TRANSITIONS.get(self._state, frozenset())
        if target not in allowed:
            logger.warning(
                "Illegal state transition %s -> %s (allowed: %s)",
                self._state.name,
                target.name,
                ", ".join(sorted(s.name for s in allowed)) or "none",
            )
            return False

        guard = self._guards.get(target)
        if guard is not None and not guard():
            logger.info("State transition to %s vetoed by guard", target.name)
            return False

        old = self._state
        self._state = target
        logger.debug("State transition %s -> %s", old.name, target.name)
        self._bus.publish(StateChangedEvent(old=old.name, new=target.name))
        return True

    def can(self, action: str) -> bool:
        """Guard helper: whether ``action`` is currently permissible.

        Args:
            action: One of "start", "stop", "shutdown".

        Returns:
            True if the action's required transition is legal from the current
            state.
        """
        mapping = {
            "start": AppState.RUNNING,
            "stop": AppState.RUNNING,
            "shutdown": AppState.SHUTTING_DOWN,
        }
        target = mapping.get(action)
        if target is None:
            return False
        return target in _LEGAL_TRANSITIONS.get(self._state, frozenset())

    def set_guard(self, target: AppState, guard: Callable[[], bool] | None) -> None:
        """Register or remove a guard for transitions into ``target``.

        A guard is a zero-arg callable returning True to allow a transition
        and False to veto it. Pass ``None`` to remove an existing guard.
        """
        self._guards[target] = guard
