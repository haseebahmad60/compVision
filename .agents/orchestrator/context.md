# Context — Flame Breath Powers (Pack 1)

## Current Status
- Starting clean. No flame powers exist in the `powers/` folder yet.
- Visual systems, particle system, post-fx controller are available under `animevision/renderer/` and `animevision/powers/power_context.py`.
- Benchmark test script is under `scripts/benchmark.py`.
- Config files are under `config/powers.yaml` and `config/default.yaml`.

## Key Files to Reference
- `animevision/powers/base_power.py`: Defines the base interface for powers.
- `animevision/powers/power_context.py`: Defines the PowerContext object.
- `animevision/powers/thunder_breathing/power.py`: High quality implementation of a breathing power with states (IDLE, CHARGING, STRIKING, RECOVER), gestures, presets, and post-fx triggers.
- `animevision/powers/thunder_breathing/visuals.py`: High quality implementation of NumPy point buffer drawing, cv2.polylines, radial_glow, and presets.
- `animevision/renderer/post_fx_controller.py`: Screen effects manager.
- `tests/test_pose_powers.py`: Reference for pose-based power testing.
- `tests/test_flowing_dance.py`: Reference for hand-based power testing & memory soak tests.
