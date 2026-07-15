## 2026-07-14T23:30:29+05:00
Implement the Ninth Form power plugin package under `D:\compVision\animevision\powers\ninth_form\` and its unit tests in `D:\compVision\tests\test_ninth_form.py`.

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
1. **Gesture**: High-charge flame strike triggered by holding wrists near shoulders for >1.5 seconds and then releasing.
   - Wrists near shoulders condition: distance between left wrist and left shoulder < 0.12, and right wrist and right shoulder < 0.12.
   - Accumulate duration in a charge timer while this condition is met. If charge time > 1.5s, the power is fully charged. Moving wrists away from shoulders triggers the strike.
2. **Visuals**:
   - Cinematic red/white flame slash.
   - Spawn red/white embers using the particle system.
3. **State Machine & Post-Fx**:
   - States: `IDLE`, `CHARGING`, `STRIKING`, `RECOVER`.
   - Strict cooldowns (cooldown duration in config, e.g., 2.0s).
   - Recoil effects on strike: heavy screen zoom (`self.ctx.post_fx.trigger_zoom(target=1.20)`), camera shake (`self.ctx.post_fx.trigger_shake(amplitude=25.0)`), desaturated high-contrast grading (`self.ctx.post_fx.set_color_grading(contrast=1.5, saturation=0.2)`), and chromatic aberration (`self.ctx.post_fx.chromatic_offset = 15`).
   - Clean up sustained post-fx parameters (grading, chromatic aberration) on teardown and recovery.
4. **Presets**:
   - Capping segments and particles.
   - In `performance` preset, disable desaturated high-contrast grading and chromatic aberration.

### Unit Tests:
Create `D:\compVision\tests\test_ninth_form.py` verifying shoulder-wrist hold gestures, state transitions, cooldown limits, post-fx activations, buffer stability, and a 100-frame memory soak test.

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A Forensic Auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Write your metadata and status updates to `D:\compVision\.agents\worker_ninth_form\progress.md` and send a handoff report when complete.
