## 2026-07-14T18:30:29Z
Implement the Flame Tiger power plugin package under `D:\compVision\animevision\powers\flame_tiger\` and its unit tests in `D:\compVision\tests\test_flame_tiger.py`.

### Architectural Details:
- **Base Class**: Inherit from `BasePower` in `animevision.powers.base_power`. Do NOT import from or create any custom `base.py` file.
- **Signatures**:
  - `update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None`
  - `draw(self, overlay_rgba: np.ndarray) -> None`
  - `setup(self, ctx: PowerContext) -> None`
  - `teardown(self) -> None`
- **Zero-Allocation**: Preallocate NumPy point buffers in `__init__` or `setup` (e.g. shape `(3, max_segments, 1, 2)` or similar `np.int32` arrays) and update/slice them in-place during the draw/update loop to ensure no memory allocations occur inside `draw`.
- **Pixel Coordinates**: All drawing coordinates must be in pixel space (matching the `overlay_rgba` dimensions, e.g. 1280x720). Convert normalized MediaPipe landmarks (`[0.0, 1.0]`) to pixel coordinates using `landmark_to_pixel` from `animevision.utils.geometry` using `self.ctx.frame_size`.

### Requirements:
1. **Gesture**: Crossed wrists (distance between wrist landmarks 15 and 16 < 0.16) followed by a rapid outward slash (relative separation speed of wrists > 2.0). Calculate 3D Euclidean distance for crossed wrists, and the rate of distance change `(dist - dist_prev) / dt` for separation speed.
2. **Visuals**:
   - Central undulating flame ribbon (body) and two side ribbons (claws). Undulation should offset points perpendicular to the ribbon direction using a sine wave over time and segment index.
   - Stylized glowing tiger face silhouette polygon at the leading tip of the central ribbon. Make sure to translate, rotate, and scale this polygon in-place onto a preallocated buffer and draw it using `cv2.fillPoly` or `cv2.polylines`.
   - Spawn flame embers (orange, red, yellow) and smoke particles (grey, white) using `self.ctx.particles.spawn(...)` with pixel coordinates and velocities.
3. **State Machine**:
   - States: `IDLE`, `CHARGING`, `STRIKING`, `RECOVER`.
   - Strike triggers recoil on release: screen shake (amplitude=15.0), camera zoom (target=1.10), screen flash (color=(0, 69, 255) BGR, alpha=0.8), shockwave centered at wrists.
4. **Presets**:
   - `performance`: 1 ribbon, 10 segments, low particle rate.
   - `balanced`: 3 ribbons, 20 segments, medium particle rate.
   - `cinematic`: 3 ribbons, 40 segments, high particle rate.

### Unit Tests:
Create `D:\compVision\tests\test_flame_tiger.py` utilizing the real `PowerContext` and test patterns from `tests/test_pose_powers.py` or `tests/test_flowing_dance.py`. Verify crossed-wrist classification, strike speed triggers, state transitions, buffer stability (verifying NumPy memory address consistency), and a 100-frame memory soak test.
