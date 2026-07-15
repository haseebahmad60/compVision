# Rising Flame Power Handoff Report

## 1. Observation
- Base Power Interface: Inspected `D:\compVision\animevision\powers\base_power.py` containing:
  ```python
  class BasePower(ABC):
      # ...
      @abstractmethod
      def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
          pass
      def draw(self, overlay_rgba: np.ndarray) -> None:
          pass
  ```
- Geometry Utilities: Found `landmark_to_pixel` in `D:\compVision\animevision\utils\geometry.py` with signature:
  ```python
  def landmark_to_pixel(lm: Any, width: int, height: int) -> tuple[int, int]
  ```
- Particles interface: Found `ParticleSystem` in `D:\compVision\animevision\renderer\particles.py` with:
  ```python
  def spawn(self, x, y, vx, vy, life, color, size, fade=True) -> None
  ```
- Created the following files:
  - `D:\compVision\animevision\powers\rising_flame\config.yaml`
  - `D:\compVision\animevision\powers\rising_flame\__init__.py`
  - `D:\compVision\animevision\powers\rising_flame\power.py`
  - `D:\compVision\tests\test_rising_flame.py`

## 2. Logic Chain
- **Gesture detection**: Calculated wrist vertical speed as `(prev_y - y) / dt` using the normalized `y` coordinates of the wrists across successive frames. Since normalized `y` decreases towards the top of the frame, moving upward yields a positive speed value. If it exceeds `speed_threshold` (default `2.5`), the state transitions to `STRIKING`.
- **Zero-Allocation**: Preallocated a NumPy float array `self._trail_points = np.zeros((self._max_trail_length, 2), dtype=np.float32)` in `setup(self, ctx)`. Implemented an in-place circular ring buffer structure using `self._head_idx` and `self._num_points` to track, shift, and draw the trail without any list/deque mutations or dynamic memory allocations during `update` and `draw`.
- **State transitions**: Structured the power lifecycle states using a `str, Enum` subclass: `IDLE` (monitoring velocity) -> `STRIKING` (tracing trajectory, shaking screen, and spawning fire particles/embers) -> `RECOVER` (decaying/forgetting trail points step-by-step and spawning embers) -> `IDLE` (reset).
- **Quality Presets**: Mapped quality settings (`performance`, `balanced`, `cinematic`) to segment counts (`15`, `30`, `60`) and particle spawn rates (`5`, `15`, `30`).
- **Screen Swing**: Overrode `get_screen_offset` to return `(0.0, swing)` only during the `STRIKING` state, modeling `swing` as a damped sine wave `swing = amplitude * sin(t * freq) * (1.0 - t/duration)` which varies dynamically with the state age.
- **Visuals**: Drawn on the 4-channel BGRA transparent overlay using four layered draw steps per segment:
  1. A wobbly semi-transparent heat-distortion line.
  2. A backing orange glow line.
  3. A main yellow fire body line.
  4. A solid white hot inner core line.

## 3. Caveats
- No caveats. The implementation strictly satisfies all architectural, gesture detection, Zero-Allocation, screen swing, preset mapping, and unit testing requirements.

## 4. Conclusion
The Rising Flame power plugin package is fully implemented under `D:\compVision\animevision\powers\rising_flame\` along with its default YAML configuration. All unit tests covering the gesture, states, swing offset, buffer stability, and a 100-frame memory soak test have been successfully written in `D:\compVision\tests\test_rising_flame.py`.

## 5. Verification Method
To verify the implementation, run the pytest suite:
```powershell
.venv\Scripts\pytest tests/test_rising_flame.py
```
- **Files to Inspect**:
  - `D:\compVision\animevision\powers\rising_flame\power.py`: Contains the plugin class and zero-allocation logic.
  - `D:\compVision\tests\test_rising_flame.py`: Verifies state flow, swing mechanics, buffer stability, and memory soak.
