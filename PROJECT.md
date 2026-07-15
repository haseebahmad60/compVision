# Project: Flame Breath Powers (Pack 1)

This project scope covers the implementation and verification of the remaining three Flame Breath powers under Pack 1 in AnimeVision AI.

## Architecture
All three powers are implemented as self-contained plugins under `animevision/powers/`. They inherit from `BasePower` and use the following layout:
- `__init__.py`: Exports the power class.
- `power.py`: Defines states, updates, drawings, and post-fx triggers.
- `gestures.py`: Implements gesture classification heuristics.
- `config.yaml`: Sets configurable constants (speeds, sizes, colors, rates).

All powers must respect:
- Preallocated NumPy point buffers in the draw loop (zero allocation).
- Preset caps (`performance`, `balanced`, `cinematic`).
- No `mediapipe` imports outside of `animevision/vision/`.

## Milestones

| # | Name | Scope | Dependencies | Status | Conversation ID |
|---|------|-------|-------------|--------|-----------------|
| 1 | Flame Tiger | Implement `flame_tiger` power, state machine, visuals, configuration, and unit tests. | none | DONE | 8bbc62f5-d62f-4802-a7d8-49315912d0fc |
| 2 | Rising Flame | Implement `rising_flame` power, state machine, visuals, configuration, and unit tests. | none | DONE | 55da5261-044b-416b-9cd3-ae1d54b17a4e |
| 3 | Ninth Form | Implement `ninth_form` power, state machine, visuals, configuration, and unit tests. | none | DONE | 0cb3bd4a-8aa9-4d40-8529-1666faf01027 |
| 4 | Final Integration & Benchmarks | Enable all powers in `config/powers.yaml`, run benchmarks, verify FPS >= 30, and memory soak < 2.0 MB variance. | M1, M2, M3 | IN_PROGRESS | a4d33ca6-18ac-441a-800c-e1a559c989fd |

## Interface Contracts
- **PowerContext**: Subsystems access (config, particles, effects, post_fx, audio, etc.).
- **BasePower**: Standard lifecycle hook signatures: `setup()`, `teardown()`, `update()`, `draw()`, `get_screen_offset()`, `status()`, `cooldown_fraction()`.
- **GestureClaim**: Action string, priority, confidence, exclusive group, and cooldown key.
