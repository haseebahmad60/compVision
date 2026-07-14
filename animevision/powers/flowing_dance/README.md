# Flowing Dance Power

A wrist trajectory tracking power that draws a persistent, decaying water trail following the user's active hand.

## Pose Mapping
- Traces any high-confidence detected hand wrist.
- Adds points to the trail deque when hand is actively tracked, and slowly decays (pops oldest points) when tracking is lost.

## States
1. **ACTIVE:** Draws the fading, tapered curved water trail and emits splash particles at the leading tip.
