# Whirlpool Power

A two-hand rotation gesture that charges and releases a bounded water vortex funnel at the midpoint between the hands.

## Pose Mapping
- Both hands must be detected.
- The angle of the relative vector between the hands must rotate continuously by at least 270 degrees (`1.5 * pi`) in a short window.

## States
1. **IDLE:** Checks for rotation.
2. **CHARGING:** Shimmering charged bubble grows at hands midpoint.
3. **STRIKING:** Expanding 3D water vortex funnel centered at hand midpoint, spawning high-velocity splashes.
4. **RECOVER:** Post-cast cooldown.
