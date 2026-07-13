"""Generate small deterministic PCM sound effects for bundled powers."""

from __future__ import annotations

import math
import struct
import wave
from collections.abc import Callable
from pathlib import Path

SAMPLE_RATE = 22_050
AMPLITUDE = 0.72


def _write(path: Path, duration: float, sample: Callable[[float], float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame_count = int(SAMPLE_RATE * duration)
    frames = bytearray()
    for index in range(frame_count):
        t = index / SAMPLE_RATE
        attack = min(1.0, t / 0.025)
        release = min(1.0, max(0.0, duration - t) / 0.10)
        value = max(-1.0, min(1.0, sample(t) * attack * release * AMPLITUDE))
        frames.extend(struct.pack("<h", int(value * 32767)))
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(frames)


def _web_shot(t: float) -> float:
    frequency = 980.0 - 690.0 * min(1.0, t / 0.24)
    snap = math.sin(2.0 * math.pi * frequency * t) * math.exp(-t * 11.0)
    filament = math.sin(2.0 * math.pi * 1450.0 * t) * math.exp(-t * 24.0)
    return snap * 0.78 + filament * 0.22


def _charge(t: float) -> float:
    frequency = 82.0 + 145.0 * min(1.0, t / 1.15)
    phase = 2.0 * math.pi * frequency * t
    pulse = 0.78 + 0.22 * math.sin(2.0 * math.pi * 7.0 * t)
    return (math.sin(phase) * 0.58 + math.sin(phase * 2.01) * 0.27) * pulse


def _beam_fire(t: float) -> float:
    bass = math.sin(2.0 * math.pi * (96.0 - 34.0 * t) * t)
    core = math.sin(2.0 * math.pi * 360.0 * t + math.sin(t * 31.0) * 0.8)
    shimmer = math.sin(2.0 * math.pi * 730.0 * t) * math.exp(-t * 3.2)
    return bass * 0.56 + core * 0.28 + shimmer * 0.16


def main() -> None:
    """Write all committed power audio assets."""
    root = Path(__file__).resolve().parents[1] / "assets" / "sounds"
    _write(root / "spiderman_web" / "fire.wav", 0.32, _web_shot)
    _write(root / "kamehameha" / "charge.wav", 1.25, _charge)
    _write(root / "kamehameha" / "fire.wav", 0.82, _beam_fire)


if __name__ == "__main__":
    main()
