## 2026-07-14T18:04:10Z
Perform research on the AnimeVision AI codebase to prepare for the implementation of the three remaining Flame Breath powers (Flame Tiger, Rising Flame, and Ninth Form) under Pack 1.
Your analysis should cover:
1. The standard plugin layout for powers, referencing `powers/_template` and other existing powers like `thunder_breathing` and `flowing_dance`.
2. Gesture detection logic: how coordinates, speeds, distances (e.g., between wrists), wrist orientation, or timing are calculated from pose/hands tracking.
3. Visuals rendering: how NumPy point buffers are preallocated and used in the drawing loop to avoid dynamic memory allocations, how presets (performance, balanced, cinematic) control caps, and how particle systems are spawned.
4. Post-fx controller: how the post-fx properties (shake, zoom, color grading, chromatic offset, vignettes, shockwaves) are used by state transitions.
5. Registration: how new powers are registered in `animevision/powers/registry.py` and enabled in `config/powers.yaml`.

Write your findings to `.agents/explorer_1/analysis.md` and send a handoff message back with a link to the report.
