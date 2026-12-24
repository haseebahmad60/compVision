"""Typed gesture conflict policy for resolving competing visual power claims."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["GestureClaim", "GestureConflictPolicy"]


@dataclass(frozen=True)
class GestureClaim:
    """A claim representing a request to trigger an action from a gesture."""

    action: str
    priority: int
    confidence: float
    exclusive_group: str
    cooldown_key: str


class GestureConflictPolicy:
    """Resolves competing gesture actions using typed GestureClaims and cooldown keys."""

    def __init__(self) -> None:
        """Initialize the cooldown mapping."""
        self._cooldowns: dict[str, float] = {}

    def update(self, dt: float) -> None:
        """Decrease remaining cooldown durations.

        Args:
            dt: Elapsed frame time in seconds.
        """
        for key in list(self._cooldowns.keys()):
            self._cooldowns[key] = max(0.0, self._cooldowns[key] - dt)
            if self._cooldowns[key] <= 0.0:
                self._cooldowns.pop(key, None)

    def trigger_cooldown(self, key: str, duration: float) -> None:
        """Set a cooldown key to prevent actions associated with it.

        Args:
            key: Cooldown identifier.
            duration: Cooldown duration in seconds.
        """
        if duration > 0.0:
            self._cooldowns[key] = duration

    def is_on_cooldown(self, key: str) -> bool:
        """Return True if the specified cooldown key is active.

        Args:
            key: Cooldown identifier.
        """
        return self._cooldowns.get(key, 0.0) > 0.0

    def resolve(self, claims: list[GestureClaim]) -> GestureClaim | None:
        """Filter out active cooldowns and return the winning claim.

        Args:
            claims: List of candidate gesture claims.
        """
        if not claims:
            return None

        # 1. Filter out claims currently on cooldown
        active_claims = [c for c in claims if not self.is_on_cooldown(c.cooldown_key)]
        if not active_claims:
            return None

        # 2. Group by exclusive_group and select the highest priority (confidence as tie-breaker)
        by_group: dict[str, list[GestureClaim]] = {}
        for c in active_claims:
            by_group.setdefault(c.exclusive_group, []).append(c)

        winning_claims: list[GestureClaim] = []
        for group_claims in by_group.values():
            group_claims.sort(key=lambda x: (x.priority, x.confidence), reverse=True)
            winning_claims.append(group_claims[0])

        # 3. Overall winner among the group winners
        winning_claims.sort(key=lambda x: (x.priority, x.confidence), reverse=True)
        return winning_claims[0]
