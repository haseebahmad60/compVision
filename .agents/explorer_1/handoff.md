# Handoff Report — explorer_1

## 1. Observation
*   Located the codebase at `D:\compVision` using `find_by_name`.
*   Located standard power plugin layout under `animevision/powers/` including template at `animevision/powers/_template/`.
*   Observed `BasePower` class in `animevision/powers/base_power.py`, lines 47-57:
    ```python
    @abstractmethod
    def update(self, hands: list[HandResult], pose: PoseResult | None, dt: float) -> None:
        pass

    def draw(self, overlay_rgba: np.ndarray) -> None:
        pass
    ```
*   Observed `OneEuroFilter` and other geometry utilities in `animevision/utils/geometry.py`.
*   Observed preallocated NumPy point buffer configuration in `animevision/powers/thunder_breathing/visuals.py`, lines 24-30:
    ```python
    # Preallocate maximum bounds (12 bolts, 12 segments = 13 points each)
    self._max_bolts = 12
    self._max_segments = 12
    self._point_buffers = np.zeros(
        (self._max_bolts, self._max_segments + 1, 1, 2), dtype=np.int32
    )
    self._curves = tuple((self._point_buffers[index],) for index in range(self._max_bolts))
    ```
*   Observed quality preset logic in `animevision/powers/thunder_breathing/visuals.py`, lines 67-75:
    ```python
    if preset == "performance":
        max_b = 3
        segments = 6
    elif preset == "balanced":
        max_b = 6
        segments = 8
    else:  # cinematic
        max_b = 12
        segments = 12
    ```
*   Observed `ParticleSystem` pool pattern in `animevision/renderer/particles.py`, lines 32-35:
    ```python
    def __init__(self, max_particles: int = 500) -> None:
        self.max_particles = max_particles
        self.pool = [Particle() for _ in range(max_particles)]
    ```
*   Observed `PostFxController` properties and update mechanism in `animevision/renderer/post_fx_controller.py`, lines 128-160.
*   Observed auto-discovery mechanism in `animevision/powers/registry.py`, lines 27-36:
    ```python
    for path in powers_dir.iterdir():
        if path.is_dir() and not path.name.startswith("_"):
            if exclude and path.name in exclude:
                continue
            if not (path / "power.py").is_file():
                continue
            module_name = f"animevision.powers.{path.name}.power"
            module = importlib.import_module(module_name)
    ```
*   Observed `config/powers.yaml` enabled lists and keybind mapping lists.

## 2. Logic Chain
1.  **Layout**: The observations of `powers/_template` and existing powers (`thunder_breathing`, `flowing_dance`) show a strict folder structure and standard subclassing of `BasePower`. Thus, the three new Flame Breath powers must follow this structure exactly.
2.  **Gesture**: The existing heuristics in `spiderman_web` and `thunder_breathing` utilize time-based speed calculations (coordinate change over `dt`), distance calculations via `utils/geometry.py`, and pose landmarks from `PoseResult`. Therefore, Flame Tiger crossed wrists ($d(P_{15}, P_{16}) < 0.16$ followed by relative speed $> 2.0$), Rising Flame upward vertical speed, and Ninth Form shoulder proximity ($d(P_{15}, P_{11}) < 0.12$ and $d(P_{16}, P_{12}) < 0.12$ for $>1.5\text{s}$) can be calculated cleanly using these exact mechanisms.
3.  **Visuals & Rendering**: `thunder_breathing` and `flowing_dance` show that allocating arrays in the drawing loop is forbidden. The preallocated `np.zeros` array buffer pattern (specifically sliced shapes like `(max_bolts, max_segments + 1, 1, 2)`) avoids runtime memory allocation when passed to `cv2.polylines`. Presets (`performance`, `balanced`, `cinematic`) check the quality mode and cap the segments/particles.
4.  **Post-Fx**: `PostFxController` triggers are standard envelope functions like `trigger_shake`, `trigger_zoom`, `trigger_flash`, `trigger_shockwave` for transient recoil. Sustained parameters (color grading, chromatic offset, trails) are set during the firing state and cleared in recovery/teardown.
5.  **Registry**: The dynamic scanner imports any power subclassing `BasePower` under `powers/*/power.py` unless the folder starts with `_` or is in the exclude list. Hence, the new powers will register automatically once enabled in `config/powers.yaml`.

## 3. Caveats
*   The research was performed entirely in read-only mode. No code execution of the engine was verified live due to terminal command permission constraints.
*   Assumed that quality preset names (`performance`, `balanced`, `cinematic`) are standard throughout all powers.
*   Assumed that wrist landmarks 15 and 16 from the pose tracker are the primary tracking mechanism for crossed/slashed wrists.

## 4. Conclusion
The AnimeVision AI codebase is fully prepared for the implementation of the three remaining Flame Breath Pack 1 powers (Flame Tiger, Rising Flame, and Ninth Form). They can be implemented completely under `animevision/powers/` as self-contained plugins without any modifications to the core engine.

## 5. Verification Method
*   Inspect the detailed report written at `D:\compVision\._agents\explorer_1\analysis.md` (or `.agents/explorer_1/analysis.md`).
*   Validate file locations: `animevision/powers/flame_tiger/`, `animevision/powers/rising_flame/`, `animevision/powers/ninth_form/`.
*   Run the test command `pytest` to verify the codebase testing status.
