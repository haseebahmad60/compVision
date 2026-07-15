# Original User Request

## Initial Request — 2026-07-14T23:02:38+05:00

Implement the remaining three Flame Breath powers (Flame Tiger, Rising Flame, Ninth Form) under Pack 1 in `D:\\compVision` following the existing self-contained plugin layout, configuration constraints, post-fx controller interfaces, and test suites.

Working directory: D:\\compVision
Integrity mode: benchmark

## Requirements

### R1. Flame Tiger Power
- Implement `animevision/powers/flame_tiger/` package following the standard plugin layout.
- **Gesture:** Crossed wrists (distance between wrists < 0.16) followed by a rapid outward slash (relative speed > 2.0).
- **Visuals:** Central undulating flame ribbon (body) and two side ribbons (claws) using preallocated point buffers, with a stylized glowing tiger face silhouette polygon at the leading tip. Emits flame embers and smoke particles.
- **State Machine:** Triggers recoil (shake, zoom, red/orange flash, shockwave) on release.

### R2. Rising Flame Power
- Implement `animevision/powers/rising_flame/` package following the standard plugin layout.
- **Gesture:** Rapid upward vertical slash of the wrists (vertical speed > threshold).
- **Visuals:** Upward-flowing orange fire slash, embers, and heat distortion.
- **State Machine:** Triggers vertical screen swing/shake on release.

### R3. Ninth Form Power
- Implement `animevision/powers/ninth_form/` package following the standard plugin layout.
- **Gesture:** High-charge flame strike triggered by holding wrists near shoulders for >1.5 seconds and then releasing.
- **Visuals:** Cinematic red/white flame slash, heavy screen zoom, camera shake, desaturated high-contrast grading, and chromatic aberration.
- **Constraints:** Respects strict cooldowns and quality preset caps.

### R4. Performance and Memory Stability
- All visual rendering must use preallocated NumPy point buffers to ensure zero memory allocations inside the drawing loop.
- All powers must register correctly under `config/powers.yaml` and support quality presets (`performance`, `balanced`, `cinematic`).
- No `mediapipe` imports may exist outside the `animevision/vision/` directory.

## Acceptance Criteria

### Testing & Verification
- [ ] Create `tests/test_flame_tiger.py`, `tests/test_rising_flame.py`, and `tests/test_ninth_form.py` verifying gestures, state transitions, buffer stability, and memory soak.
- [ ] `pytest -q` runs and passes all tests (including new ones) successfully.
- [ ] `ruff check .` returns zero errors or warnings.
- [ ] `git diff --check` shows no whitespace errors.

### Performance & Memory Guardrails
- [ ] `scripts/benchmark.py` completes successfully and reports FPS >= 30 on CPU at 1280x720 for all presets.
- [ ] Memory variance during a 100-frame soak test for each power remains strictly under 2.0 MB.
