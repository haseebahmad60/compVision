# Water Dragon Power

A pose-charged directional cast power that launches an undulating snake-like water dragon spline in the direction of the hands' thrust.

## Pose Mapping
- Charging: Both wrists held close to the chest center (`distance < 0.25`).
- Cast Trigger: Both wrists pushed forward rapidly (`velocity >= 1.8`).
- Cast Direction: Unit vector from shoulders midpoint to wrists midpoint at trigger frame.

## States
1. **IDLE:** Checks for chest proximity.
2. **CHARGING:** Glowing concentrated water aura at the chest midpoint.
3. **STRIKING:** Undulating procedural water dragon spline flies towards direction with a white head core.
4. **RECOVER:** Post-cast cooldown.
