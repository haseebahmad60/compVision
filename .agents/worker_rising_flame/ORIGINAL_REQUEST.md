## 2026-07-14T18:30:29Z
Implement the Rising Flame power plugin package under `D:\compVision\animevision\powers\rising_flame\` and its unit tests in `D:\compVision\tests\test_rising_flame.py`.

### Architectural Details:
- **Base Class**: Inherit from `BasePower` in `animevision.powers.base_power`.
- **Signatures**:
  - `update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None`
  - `draw(self, overlay_rgba: np.ndarray) -> None`
  - `setup(self, ctx: PowerContext) -> None`
  - `teardown(self) -> None`
- **Zero-Allocation**: Preallocate NumPy point buffers in `__init__` or `setup` and update them in-place to avoid dynamic memory allocation.
- **Pixel Coordinates**: Convert normalized landmarks to pixel space using `landmark_to_pixel` and `self.ctx.frame_size`.

### Requirements:
1. **Gesture**: Rapid upward vertical slash of the wrists (vertical speed > threshold, e.g. 2.5). Calculate vertical velocity of wrists as `(prev_y - y) / dt` (using normalized coordinates, y decreases towards the top of the frame).
2. **Visuals**:
   - Upward-flowing orange fire slash, embers, and heat distortion.
   - Draw the slash using preallocated point buffers tracing the wrist trajectory upwards.
   - Spawn orange/yellow fire particles.
3. **State Machine**:
   - States: `IDLE`, `STRIKING`, `RECOVER`.
   - Triggers vertical screen swing/shake on release. Specifically, override `get_screen_offset(self)` to return `(0.0, swing)` during the `STRIKING` state, where `swing` varies dynamically as a function of `self._age`.
4. **Presets**:
   - Map quality levels (`performance`, `balanced`, `cinematic`) to caps on segments and particle rates.

### Unit Tests:
Create `D:\compVision\tests\test_rising_flame.py` verifying gesture detection, vertical swing offset, state transitions, buffer stability, and a 100-frame memory soak test.

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A Forensic Auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Write your metadata and status updates to `D:\compVision\.agents\worker_rising_flame\progress.md` and send a handoff report when complete.
