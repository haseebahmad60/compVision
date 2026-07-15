# AnimeVision AI Power Plugin Research: Flame Breath Pack 1

## Executive Summary
This report analyzes the AnimeVision AI codebase to prepare for the implementation of the three remaining Flame Breath Pack 1 powers: **Flame Tiger**, **Rising Flame**, and **Ninth Form**. It defines the plugin layout, gesture detection mechanics, allocation-stable visuals rendering, post-effects integration, and registration pipeline, ensuring the upcoming implementation conforms exactly to the project's engineering standards.

---

## 1. Standard Plugin Layout for Powers

Every power in AnimeVision AI is structured as a self-contained, auto-discovered Python package under `animevision/powers/`. The standard layout consists of the following files:

```
animevision/powers/<power_name>/
├── __init__.py      # Exports the power class (e.g., FlameTigerPower)
├── power.py         # Subclass of BasePower defining states, updates, and drawings
├── gestures.py      # Heuristic gesture classifiers (returns GestureClaim or None)
├── config.yaml      # Plugin-specific parameters (speeds, sizes, colors, rates)
└── README.md        # Documentation and demo description
```

### Subsystem Lifecycle Methods
All custom powers inherit from `BasePower` (defined in `animevision/powers/base_power.py`) and implement the following lifecycle hooks:

*   **`__init__(self)`**: Sets initial state variables, caches, and registers default configuration structures (e.g., self.state = "idle").
*   **`setup(self, ctx: PowerContext)`**: Invoked once when the power becomes active. Preloads settings from YAML, loads sounds via `ctx.audio`, and initializes/allocates visuals.
*   **`teardown(self)`**: Invoked when the power is deselected or deactivated. Resets sustained post-fx changes and cleans up running animations or particle budgets.
*   **`update(self, hands: list[HandResult], pose: PoseResult | None, dt: float)`**: Advances simulation variables, tracks remaining cooldowns, executes gesture check heuristics, and drives internal state transitions.
*   **`draw(self, overlay_rgba: np.ndarray)`**: Renders overlay primitives directly onto a preallocated RGBA screen canvas.
*   **`get_screen_offset(self) -> tuple[float, float]`**: Returns an `(offset_x, offset_y)` tuple to apply deterministic camera swing/shake in the hot path.
*   **`status(self) -> dict[str, Any]`**: Exposes lightweight, read-only state indicators (e.g., active state, charge progress) to the HUD.
*   **`cooldown_fraction(self) -> float`**: Returns a float in `[0.0, 1.0]` representing the ready state of the power for visual HUD bars.

### Reference Implementations
*   `powers/_template`: Provides the simplest pattern of coordinate caching and radial glow drawing.
*   `powers/flowing_dance`: Uses a rolling coordinate buffer (`collections.deque`) and path drawing to create a continuous water trail from hand wrist coordinates.
*   `powers/thunder_breathing`: Implements a multi-state machine (`IDLE` $\rightarrow$ `CHARGING` $\rightarrow$ `STRIKING` $\rightarrow$ `RECOVER`), complex multi-hand coordinates caching, camera vibration offsets, and dynamic screen post-effects.

---

## 2. Gesture Detection Logic

The gesture engine is rule-based and relies on geometric calculations derived from MediaPipe landmark tracking (wrapped as `Landmark` objects with normalized coordinates in `[0.0, 1.0]` relative to the camera frame).

### Coordinate Mapping & Calculations
1.  **Pixel Mapping**: `landmark_to_pixel(lm, width, height)` converts normalized coordinates to clamped pixel coordinates on the active resolution (e.g., $1280 \times 720$).
2.  **Distance Calculations**: `distance(a, b)` in `animevision/utils/geometry.py` extracts coordinate tuples or landmarks and returns their Euclidean distance:
    $$d = \sqrt{(a_x - b_x)^2 + (a_y - b_y)^2 + (a_z - b_z)^2}$$
3.  **Speed/Velocity calculations**: Position differentials are cached across frames and divided by the elapsed time `dt`. For example, fingertip or wrist velocity is calculated as:
    $$v_x = \frac{x_{\text{current}} - x_{\text{prev}}}{dt}, \quad v_y = \frac{y_{\text{current}} - y_{\text{prev}}}{dt}$$
    The scalar speed is computed using $v = \text{math.hypot}(v_x, v_y)$.
4.  **Wrist Orientation / Angles**: Derived using `angle_between(a, b, c)` which returns the angle in degrees at vertex `b` utilizing normal vectors and trigonometric ratios.
5.  **Timing & Hold Thresholds**: Timing is integrated in `update` by accumulating `dt`: `self._age += dt`. Holds are validated by incrementing a duration variable while condition requirements are satisfied.

### Gesture Proposals for Flame Breath Pack 1

#### 1. Flame Tiger (Crossed Wrists & Outward Slash)
*   **Crossed Wrists Detect**: Wrist landmarks $15$ (left) and $16$ (right) are monitored from `PoseResult`. The wrists are crossed if their normalized distance is below a threshold:
    $$\text{distance}(P_{15}, P_{16}) < 0.16$$
*   **Outward Slash Detect**: Transitioning from crossed to uncrossed state. Let $D_{\text{current}}$ and $D_{\text{prev}}$ be the Euclidean distances between wrists. Relative separation speed is calculated as:
    $$v_{\text{rel}} = \frac{D_{\text{current}} - D_{\text{prev}}}{dt}$$
    An outward slash is detected if $v_{\text{rel}} > 2.0$ while in the `CROSSED` state.

#### 2. Rising Flame (Upward Slash)
*   **Upward Slash Detect**: Tracks vertical wrist coordinates. In MediaPipe, $y$ decreases towards the top of the frame. Vertical speed for a wrist is computed as:
    $$v_y = \frac{y_{\text{prev}} - y_{\text{current}}}{dt}$$
    A slash is triggered if $v_y > \text{threshold}$ (configured in YAML, typically $2.5$).

#### 3. Ninth Form (Wrists near Shoulders Hold & Release)
*   **Wrists near Shoulders**: Left wrist ($15$) near left shoulder ($11$), and right wrist ($16$) near right shoulder ($12$). This posture is active if:
    $$\text{distance}(P_{15}, P_{11}) < 0.12 \quad \text{and} \quad \text{distance}(P_{16}, P_{12}) < 0.12$$
*   **Hold**: A charge timer accumulates time while this condition is met.
*   **Trigger**: If the charge timer exceeds $1.5$ seconds, moving wrists away from shoulders triggers the high-charge slash.

---

## 3. Visuals Rendering & Performance Optimization

To achieve a stable $30$ FPS on CPUs and prevent garbage collection stutters, the codebase enforces strict constraints against per-frame memory allocation.

### Preallocated NumPy Point Buffers
During the power's `setup()` method, NumPy coordinate arrays are preallocated. For example, `ThunderVisuals` allocates a single multi-dimensional array for its lightning paths:
```python
self._point_buffers = np.zeros((self._max_bolts, self._max_segments + 1, 1, 2), dtype=np.int32)
```
The shape includes a unit dimension (size 1) because `cv2.polylines` requires arrays of shape `(N, 1, 2)`. 

In the drawing loop:
1.  Individual paths are modified **in-place** to avoid copying coordinates:
    ```python
    points = self._point_buffers[bolt]
    points[index, 0, 0] = int(calculated_x)
    points[index, 0, 1] = int(calculated_y)
    ```
2.  Drawing is executed by passing a slice of the preallocated buffer as a 1-tuple (to represent a single curve) to OpenCV:
    ```python
    curve = (self._point_buffers[bolt, :segments + 1],)
    cv2.polylines(overlay_rgba, curve, False, color, thickness, cv2.LINE_AA)
    ```

### Quality Presets
The active quality preset (`performance`, `balanced`, or `cinematic`) is loaded from `PowerContext.post_fx.preset` and controls:
*   **Complexity Caps**: Capping the maximum active elements (segments and path counts) that are calculated and drawn.
*   **Feature Flags**: Disabling expensive visual layers (like outer glow passes, speed lines, or chromatic aberration) on `performance` mode.
*   **Particle Spawn Rates**: Limiting the maximum particles spawned per frame.

| Quality Preset | Typical Segments | Auxiliary Effects |
| :--- | :--- | :--- |
| **`performance`** | Low (e.g., 6–8 segments) | Sparks only, no outer glows, no chromatic aberration |
| **`balanced`** | Medium (e.g., 8–16 segments) | Sparks + basic glow, standard post-effects |
| **`cinematic`** | High (e.g., 16–32 segments) | Heavy glows, speed lines, full trails, chromatic aberration |

### Particle System Pool Pattern
The `ParticleSystem` (in `animevision/renderer/particles.py`) maintains a preallocated pool of `Particle` objects.
*   **Spawn**: Iterates through the preallocated list to find the first slot where `active == False`, re-initializes it in-place, and sets `active = True`.
*   **Update**: Integrates velocities into coordinates ($x \leftarrow x + v_x \cdot dt$) and decrements particle life.
*   **Draw**: Calculates transparency based on the remaining lifetime ratio and draws anti-aliased circles (`cv2.circle`) using BGR colors mapped to BGRA.

---

## 4. Post-Fx Controller & State Transitions

The post-processing framework (`animevision/renderer/post_fx_controller.py`) manages full-screen visual envelopes and shader parameters.

### Post-Fx Parameters
*   **Camera Shake (`trigger_shake`)**: Generates rapid frame translation offsets (`swing_offset`) based on sinusoidal decay.
*   **Camera Zoom (`trigger_zoom`)**: Linearly increases `zoom_factor` towards a target and decays it back to $1.0$ over time.
*   **Screen Flash (`trigger_flash`)**: Blends a full-screen color layer using a decaying alpha coefficient.
*   **Vignette (`set_vignette`)**: Renders a dark frame border with configurable intensity.
*   **Color Grading (`set_color_grading`)**: Modifies contrast, saturation, and brightness coefficients in the compositing pass.
*   **Shockwaves (`trigger_shockwave`)**: Renders expanding refraction ring distortions centered on an impact coordinate.
*   **Motion Trails (`set_trails`)**: Adjusts the size of the rolling frame history buffer to draw fading afterimages.
*   **Chromatic Separation (`chromatic_offset`)**: Controls the pixel separation distance between color channels (Red, Green, Blue) during composition.

### State Transitions Integration
Powers integrate with post-fx through state machine transitions, as demonstrated in `thunder_breathing`:

```
   IDLE               CHARGING                  STRIKING               RECOVER
[Cooldown]  ──►  [Wrist Raised]  ──►  [Wrist Released / Fire]  ──►  [Strike Done]
                      │                           │                         │
               Emits embers.                 Triggers:                 Resets:
               Aura pulses.                  - trigger_shake()         - chromatic_offset = 0
                                             - trigger_zoom()          - set_trails(length=0)
                                             - trigger_flash()
                                             - trigger_shockwave()
                                             - chromatic_offset = 12
                                             - set_trails(length=6)
```

1.  **Preparation/Charge State**: Ambient glows and small particles are generated.
2.  **Firing State (Release)**: Instantaneous, high-impact parameters are fired once using envelope triggers (`trigger_shake`, `trigger_zoom`, `trigger_flash`, `trigger_shockwave`). Sustained parameters (like color grading presets, chromatic aberration offset, or motion trails) are set to high values.
3.  **Active Strike State**: The post-fx parameters decay naturally in `PostFxController.update(dt)`.
4.  **Recovery/Idle State**: Upon transition back to recovery or idle, the power's `_reset()` (or `teardown()`) method explicitly resets sustained parameters (`chromatic_offset = 0`, `set_trails(length=0)`) to clean the screen.

---

## 5. Registration and Configuration

New powers are registered dynamically via python's import discovery and activated through configuration YAML files.

### Power Discovery
The `PowerRegistry` class (`animevision/powers/registry.py`) scans the filesystem to load plugins:
1.  It iterates over subdirectories of `animevision/powers/`.
2.  It filters out directories starting with `_` (such as `_template`) or listed in the `exclude` configuration.
3.  It verifies that `power.py` exists in the subdirectory.
4.  It imports the module `animevision.powers.<dir_name>.power`.
5.  It inspects module attributes to find subclasses of `BasePower` (excluding `BasePower` itself).
6.  It verifies that the power's `min_api` is less than or equal to the engine's `ENGINE_API_VERSION` (currently $1$).
7.  It adds the class to a dictionary mapping `power.name` to the power class.

### Configuration Configuration
To enable and map a power, edits are made to `config/powers.yaml`:

1.  **Enable the Power**: Append the registry-name of the power (must match `name` inside the power class) to the `enabled` list:
    ```yaml
    enabled:
      - thunder_breathing
      - flame_tiger     # Enabled Flame Tiger
      - rising_flame    # Enabled Rising Flame
      - ninth_form      # Enabled Ninth Form
    ```
2.  **Assign Keybinds**: Add the keycode to power name mapping in the `keybinds` dictionary (e.g., $48$ is key `0`, $49$ is key `1`, etc.):
    ```yaml
    keybinds:
      54: "thunder_breathing"
      55: "flame_tiger"
      56: "rising_flame"
      57: "ninth_form"
    ```
3.  **Add Tunables**: Plugin-specific parameters are added at the bottom of `config/powers.yaml` or inside the power's individual `config.yaml` to prevent config pollution.
