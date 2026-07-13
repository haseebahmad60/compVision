"""Non-blocking, cached audio playback with graceful headless fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from animevision.utils.logger import get_logger

__all__ = ["AudioManager"]

logger = get_logger(__name__)


class AudioManager:
    """Preload and play short sound effects through ``pygame.mixer``."""

    def __init__(self) -> None:
        """Initialize the mixer when an audio device is available."""
        self._mixer: Any | None = None
        self._sounds: dict[str, Any] = {}
        try:
            import pygame

            pygame.mixer.init()
            self._mixer = pygame.mixer
        except Exception as exc:  # noqa: BLE001 - audio is optional at runtime
            logger.warning("Audio disabled: %s", exc)

    @property
    def available(self) -> bool:
        """Return whether the mixer initialized successfully."""
        return self._mixer is not None

    def load(self, name: str, path: str) -> bool:
        """Load and cache a sound once, returning whether it succeeded."""
        if name in self._sounds:
            return True
        if self._mixer is None:
            return False
        sound_path = Path(path)
        if not sound_path.exists():
            logger.warning("Sound asset not found: %s", sound_path)
            return False
        try:
            self._sounds[name] = self._mixer.Sound(str(sound_path))
        except Exception as exc:  # noqa: BLE001 - corrupt audio must not stop visuals
            logger.warning("Could not load sound '%s': %s", name, exc)
            return False
        return True

    def play(self, name: str) -> bool:
        """Play a cached sound asynchronously."""
        sound = self._sounds.get(name)
        if sound is None:
            return False
        sound.play()
        return True

    def stop(self, name: str) -> None:
        """Stop all channels currently playing a cached sound."""
        sound = self._sounds.get(name)
        if sound is not None:
            sound.stop()

    def set_volume(self, name: str, volume: float) -> None:
        """Set cached sound volume, clamped between zero and one."""
        sound = self._sounds.get(name)
        if sound is not None:
            sound.set_volume(max(0.0, min(1.0, volume)))

    def close(self) -> None:
        """Release mixer resources."""
        self._sounds.clear()
        if self._mixer is not None:
            self._mixer.quit()
            self._mixer = None
