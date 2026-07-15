# Plan — Flame Breath Powers (Pack 1)

This plan outlines the design, implementation, and verification steps for adding the remaining three Flame Breath powers (Flame Tiger, Rising Flame, and Ninth Form) to the AnimeVision AI codebase.

## Architectural Goal
Implement a modular, stable, high-performance plugin structure for the three powers under:
- `animevision/powers/flame_tiger/`
- `animevision/powers/rising_flame/`
- `animevision/powers/ninth_form/`

All three powers must use preallocated NumPy point buffers to guarantee zero memory allocations in the draw loops, support quality presets, hook into the post-fx controller properly, and respect tracking limits/cooldowns.

## Milestones

### Milestone 1: Explorer Analysis
- **Goal**: Investigate existing gesture detection rules, coordinate systems, post-fx controller, registry loading, configuration presets (`performance`, `balanced`, `cinematic`), and determine exact math/gestures for the three new powers.
- **Verification**: Handoff report with full detailed design.

### Milestone 2: Implement Flame Tiger
- **Goal**: Implement `flame_tiger` package (gestures, state machine, visuals, configuration) and unit tests.
  - *Gesture*: Crossed wrists (dist < 0.16) -> outward slash (rel speed > 2.0).
  - *Visuals*: Central undulating flame ribbon, two side ribbons (claws) using preallocated point buffers, glowing tiger face silhouette polygon at leading tip, flame embers, and smoke particles.
  - *State*: Recoil on release (shake, zoom, red/orange flash, shockwave).
- **Verification**: Run `pytest -q tests/test_flame_tiger.py`, ruff, git diff.

### Milestone 3: Implement Rising Flame
- **Goal**: Implement `rising_flame` package (gestures, state machine, visuals, configuration) and unit tests.
  - *Gesture*: Rapid upward vertical slash of wrists (vertical speed > threshold).
  - *Visuals*: Upward-flowing orange fire slash, embers, heat distortion.
  - *State*: Vertical screen swing/shake on release.
- **Verification**: Run `pytest -q tests/test_rising_flame.py`, ruff, git diff.

### Milestone 4: Implement Ninth Form
- **Goal**: Implement `ninth_form` package (gestures, state machine, visuals, configuration) and unit tests.
  - *Gesture*: Hold wrists near shoulders for > 1.5s -> release.
  - *Visuals*: Cinematic red/white flame slash, heavy screen zoom, camera shake, desaturated high-contrast grading, chromatic aberration.
  - *Constraints*: Strict cooldowns, quality preset caps.
- **Verification**: Run `pytest -q tests/test_ninth_form.py`, ruff, git diff.

### Milestone 5: E2E Integration and Performance/Memory Benchmarking
- **Goal**: Register all three powers in `config/powers.yaml`. Run standard benchmark suite and 100-frame memory soak tests for each power.
- **Verification**:
  - Run all tests: `pytest`
  - Ruff checking: `ruff check .`
  - Git diff check: `git diff --check`
  - Performance: `python scripts/benchmark.py` reports FPS >= 30 on CPU at 1280x720.
  - Memory variance during 100-frame soak test remains strictly under 2.0 MB for each.
