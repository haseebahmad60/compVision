# Water Wheel Power

A body-following water ribbon visual effect that triggers when the user holds a circular waist-pose with elbows flared.

## Pose Mapping
- Left/Right Hips (Waist level)
- Left/Right Wrists placed close to waist level
- Left/Right Elbows flared outward beyond shoulder width

## States
1. **IDLE:** Checks pose mapping.
2. **CHARGING:** Concentrated water bubble pulsing at waist center.
3. **STRIKING:** Concentric water ribbon rotating around torso with white splash and foam particles.
4. **RECOVER:** Post-cast cooldown.
