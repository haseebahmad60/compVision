"""Tests for optional, cached audio playback."""

from __future__ import annotations

from unittest.mock import MagicMock

from animevision.core.audio import AudioManager


def test_audio_manager_caches_and_controls_loaded_sound(tmp_path) -> None:
    """A loaded sound is reused and supports play, stop, and clamped volume."""
    path = tmp_path / "effect.wav"
    path.write_bytes(b"placeholder")
    sound = MagicMock()
    mixer = MagicMock()
    mixer.Sound.return_value = sound
    audio = AudioManager.__new__(AudioManager)
    audio._mixer = mixer
    audio._sounds = {}

    assert audio.load("effect", str(path)) is True
    assert audio.load("effect", str(path)) is True
    assert mixer.Sound.call_count == 1
    assert audio.play("effect") is True
    audio.set_volume("effect", 2.0)
    audio.stop("effect")

    sound.play.assert_called_once()
    sound.set_volume.assert_called_once_with(1.0)
    sound.stop.assert_called_once()


def test_audio_manager_is_safe_when_unavailable() -> None:
    """Headless audio fallback leaves visual execution unaffected."""
    audio = AudioManager.__new__(AudioManager)
    audio._mixer = None
    audio._sounds = {}

    assert audio.available is False
    assert audio.load("missing", "missing.wav") is False
    assert audio.play("missing") is False
    audio.stop("missing")
    audio.set_volume("missing", 0.5)
