# AnimeVision AI — Implementation Guide (`IMPLEMENTATION_GUIDE.md`)

> **Companion to `ARCHITECTURE.md`.** This document is the *execution* plan:
> what to build, in what order, with what signatures, and how to prove each
> milestone is done. Every file path, class name, and method signature here is
> consistent with `ARCHITECTURE.md` (the handbook). If the two ever disagree,
> `ARCHITECTURE.md` wins — fix this file.
>
> **For AI agents (ZCode, Codex, Copilot…):** before writing any code in a
> milestone, read that milestone's section **and** `ARCHITECTURE.md` §7
> (subsystem contracts) + §11 (coding standards). Implement one milestone at a
> time, in order. Do not skip ahead.

**Status:** v1.0 · Living document · Last updated 2026-07-05
**Scope:** M0–M10. Earlier milestones are more detailed because they're built
first; later ones are intentionally lighter until earlier work validates the
patterns.

---

## Table of Contents

- [How to Use This Guide](#how-to-use-this-guide)
- [Pre-flight Checklist (do this before M0)](#pre-flight-checklist-do-this-before-m0)
- [Milestone 0 — Skeleton & Tooling](#milestone-0--skeleton--tooling)
- [Milestone 1 — Core Engine (no powers)](#milestone-1--core-engine-no-powers)
- [Milestone 2 — Vision Layer](#milestone-2--vision-layer)
- [Milestone 3 — Gesture Engine](#milestone-3--gesture-engine)
- [Milestone 4 — Renderer + Audio + Animation Kickoff](#milestone-4--renderer--audio--animation-kickoff)
- [Milestone 5 — Power Framework](#milestone-5--power-framework)
- [Milestone 6 — Web Shooter (first real power)](#milestone-6--web-shooter-first-real-power)
- [Milestone 7 — Kamehameha](#milestone-7--kamehameha)
- [Milestone 8 — Magic Drawing](#milestone-8--magic-drawing)
- [Milestone 9 — Polish + Recording](#milestone-9--polish--recording)
- [Milestone 10 — Stretch Goals](#milestone-10--stretch-goals)
- [Cross-cutting Conventions](#cross-cutting-conventions)
- [Document Changelog](#document-changelog)

---

## How to Use This Guide

Every milestone has the same shape. Memorize the headings:

| Heading | What it tells you |
|---|---|
| **Objectives** | The one-paragraph "why this milestone exists." |
| **Files to create / modify** | Exact paths. Create them in this order. |
| **Classes & key methods** | Signatures to implement. Match them verbatim — they are the contract from `ARCHITECTURE.md` §7. |
| **Expected output** | What you should *see* when it runs. If you don't see this, it's not done. |
| **Testing checklist** | Manual + automated checks to tick off. |
| **Common mistakes** | The traps. Read **before** coding, not after. |
| **Definition of Done (DoD)** | Hard gate. All boxes must be ticked before moving on. |

**Workflow per milestone:**
1. Read the milestone + relevant `ARCHITECTURE.md` sections.
2. Create files in the listed order, stubbed first (`pass` + docstring).
3. Verify the app still launches.
4. Fill in implementations one file at a time.
5. Run tests + manual verification.
6. Tick every DoD box.
7. Commit (Conventional Commits — `ARCHITECTURE.md` §21).

---

## Pre-flight Checklist (do this before M0)

These are environmental gates. **Do not start M0 until every box is ticked** —
a wrong Python version will waste hours.

- [ ] **Python 3.11 installed.** Verify: `python3.11 --version` (or
      `py -3.11 --version` on Windows). If missing, install from
      python.org. (MediaPipe wheels lag new CPython releases — see
      `ARCHITECTURE.md` §25 risk #1.)
- [ ] **Git installed** and configured (`user.name`, `user.email`).
- [ ] **Working directory** is `D:\compVision` (already the case).
- [ ] **No existing files we'd clobber.** The folder should be empty except
      `ARCHITECTURE.md` and this guide.
- [ ] **A webcam** available (built-in or USB). Needed for visual verification
      from M1 onward.
- [ ] **An editor with PEP 8 / `ruff` support** configured.

---

## Milestone 0 — Skeleton & Tooling

### Objectives
Stand up the repo: metadata, dependency manifest, package skeleton, logging,
CI config, and a runnable `main.py` that opens a window and exits cleanly. No
engine logic yet — just a green foundation everything else attaches to.

### Files to create
```
D:\compVision\
├── .gitignore
├── pyproject.toml
├── requirements.txt
├── README.md                       (short stub — full README at M9)
├── AGENTS.md                       (AI-agent onboarding — PF8)
├── LICENSE                         (MIT — PF1)
├── main.py                         (entry point)
├── config\
│   ├── default.yaml
│   └── powers.yaml
├── .github\workflows\ci.yml        (lint + test on push)
└── animevision\
    ├── __init__.py
    ├── app.py                      (Director — stubbed)
    ├── core\
    │   ├── __init__.py
    │   ├── events.py               (EventBus — PF4 stubbed at M0, used from M1)
    │   └── app_state.py            (AppStateMachine — PF5 stubbed at M0)
    └── utils\
        ├── __init__.py
        └── logger.py               (get_logger)
```

### Classes & key methods
```python
# animevision/utils/logger.py
def get_logger(name: str) -> logging.Logger: ...

# animevision/core/events.py   (PF4 — minimal but real at M0)
class Event: ...                  # frozen dataclass base
class EventBus:
    def subscribe(self, event_type, handler) -> None: ...
    def publish(self, event: Event) -> None: ...

# animevision/core/app_state.py  (PF5 — minimal but real at M0)
class AppState(Enum):
    STARTUP = auto(); RUNNING = auto(); SHUTTING_DOWN = auto()
    # PAUSED / DEBUG_OVERLAY / RECORDING added at M1+
class AppStateMachine:
    def __init__(self, bus: EventBus) -> None: ...
    @property
    def state(self) -> AppState: ...
    def transition(self, target: AppState) -> bool: ...

# animevision/app.py
class App:
    def __init__(self, config_path: str = "config/default.yaml") -> None: ...
    def run(self) -> None: ...      # M0: opens a window, drives FSM STARTUP→RUNNING→SHUTTING_DOWN
    def shutdown(self) -> None: ...
```

`main.py`:
```python
from animevision.app import App
App().run()
```

### Expected output
- `python main.py` opens an OpenCV window titled "AnimeVision AI", logs
  `INFO  AnimeVision started`, and closes cleanly on `ESC` or window-close.
- `pytest -q` runs (0 tests) and exits 0.
- `ruff check .` reports no errors.

### Testing checklist
- [ ] `python --version` in the venv reports 3.11.x
- [ ] `pip install -r requirements.txt` succeeds (no MediaPipe wheel errors)
- [ ] `python main.py` opens a window and exits on ESC
- [ ] `ruff check .` clean
- [ ] CI green on push (lint + pytest)
- [ ] `.gitignore` excludes `data/`, venv, `__pycache__`, `.venv`

### Common mistakes
- **Using system Python 3.14.** MediaPipe may have no wheel → install fails.
  Always use the 3.11 venv.
- **Committing the venv.** `.gitignore` it before `git add`.
- **Adding heavy deps (torch, onnx).** Not yet — see `ARCHITECTURE.md` §23.
- **Putting logic in `main.py`.** It should be 3 lines. Everything lives in
  `animevision/`.
- **Skipping CI.** Wire it now so it catches drift from M1 onward.

### Definition of Done
- [ ] Repo initialized, first commit on `main`
- [ ] Python 3.11 venv reproducible from `requirements.txt`
- [ ] `python main.py` opens and closes cleanly
- [ ] `ruff check .` and `pytest` both green
- [ ] CI passes on GitHub
- [ ] Folder structure matches `ARCHITECTURE.md` §5 (only the M0 subset exists)

---

## Milestone 1 — Core Engine (no powers)

### Objectives
Build the orchestration and capture layers: a robust camera, a normalized frame
context with `dt`, config loading, asset loading, performance monitoring, and a
status HUD. **No perception, no powers** — but the engine must run at a stable
framerate showing your mirrored webcam with an FPS counter.

### Files to create / modify
```
animevision\
├── app.py                          (modify — wire real subsystems + FSM + EventBus)
├── core\
│   ├── camera_manager.py
│   ├── frame_pipeline.py
│   ├── config_manager.py           (PF9 — Pydantic schema validation)
│   ├── asset_loader.py
│   └── performance_monitor.py
├── renderer\
│   ├── __init__.py
│   ├── effect_engine.py            (overlay only — compose is a passthrough for now)
│   └── hud\
│       ├── __init__.py
│       └── status_hud.py
└── utils\
    ├── __init__.py
    ├── drawing.py                  (alpha-aware text/rect helpers)
    └── logger.py                   (already from M0)

config\default.yaml                 (camera.*, debug, etc. — validated by Pydantic at startup PF9)
tests\
├── conftest.py                     (shared fixtures: FakeCamera, synthetic frames — PF10/PF12)
├── fixtures\                       (saved frames for deterministic CI — PF12)
│   └── frames\                     *.png
├── test_config_manager.py
└── test_frame_pipeline.py
```

### Classes & key methods
```python
# core/camera_manager.py
class CameraManager:
    def __init__(self, index: int, width: int, height: int, fps: int) -> None: ...
    def start(self) -> None: ...
    def read(self) -> np.ndarray | None: ...
    def release(self) -> None: ...

# core/frame_pipeline.py
@dataclass
class FrameContext:
    image_bgr: np.ndarray
    image_rgb: np.ndarray
    dt: float
    frame_index: int
    timestamp: float

class FramePipeline:
    def __init__(self, mirror: bool = True) -> None: ...
    def process(self, raw: np.ndarray) -> FrameContext: ...

# core/config_manager.py  (PF9 — now validates via Pydantic)
class ConfigManager:
    def __init__(self, defaults_path: str, overrides_path: str | None = None) -> None: ...
    def get(self, dotted_key: str, default=None): ...
    # Internally: loads YAML → validates against AppConfig model (ARCH §14.6)

# core/asset_loader.py
class AssetLoader:
    def __init__(self, root: str = "assets") -> None: ...
    def image(self, name: str) -> np.ndarray: ...        # cached, RGBA-aware
    def sound_path(self, name: str) -> str: ...
    def config(self, name: str) -> dict: ...

# core/performance_monitor.py
class PerformanceMonitor:
    def tic(self, stage: str) -> None: ...
    def toc(self, stage: str) -> None: ...
    def fps(self) -> float: ...
    def draw(self, frame: np.ndarray) -> None: ...

# renderer/hud/status_hud.py
class StatusHud:
    def __init__(self, perf: PerformanceMonitor) -> None: ...
    def draw(self, frame: np.ndarray, active_power: str | None = None) -> None: ...
```

`App.run()` now wires: CameraManager → FramePipeline → PerformanceMonitor →
StatusHud → cv2.imshow, with EventBus dispatching `FrameReadyEvent` and
`CameraDroppedEvent`, and FSM guarding STARTUP→RUNNING→SHUTTING_DOWN transitions.

**PF10 — `--demo` mode:** when `python main.py --demo`, the `CameraManager` is
replaced by a `FakeCamera` (defined in `tests/conftest.py`, reads a fixture
video from `tests/fixtures/videos/`) so the engine runs end-to-end without a
webcam. This is the onboarding path for contributors without cameras.

### Expected output
- A window showing your **mirrored** webcam feed.
- Top-left overlay: `FPS: 30` (or your camera's stable rate), `Frame: 12345`.
- Cover the camera → `read()` returns `None`, console logs a `WARNING`, app
  keeps running and reconnects when uncovered.
- `ESC` quits cleanly, camera released, no OpenCV errors on stderr.

### Testing checklist
- [ ] `tests/test_config_manager.py` — `get()` returns defaults and overrides
- [ ] `tests/test_frame_pipeline.py` — `dt > 0`, `image_rgb` is RGB not BGR,
      mirror flag works (use a synthetic array)
- [ ] Manual: FPS stays within ±2 of target for 30 seconds
- [ ] Manual: covering camera does not crash the app
- [ ] Manual: `F1` toggles a small debug line
- [ ] `ruff check .` and `pytest` green

### Common mistakes
- **Computing `dt` from wall-clock without monotonic source.** Use
  `time.perf_counter()`; `time.time()` can jump.
- **Forgetting to convert BGR→RGB** (or doing it twice). Pipeline owns this
  conversion — downstream gets `image_rgb`.
- **Allocating the overlay per frame.** `EffectEngine` must allocate once in
  `__init__`.
- **Mutating the raw frame** before passing to anything. Treat it as read-only.
- **Hardcoding resolution.** Pull from config.
- **Calling `cv2.imshow` from anywhere but `App`.** Only the Director draws the
  final window.

### Definition of Done
- [ ] All classes above implemented and wired into `App.run()`
- [ ] Mirrored webcam at configured resolution, stable FPS overlay
- [ ] Camera-drop recovery works (warning logged, loop continues)
- [ ] Config-driven (change `default.yaml`, restart, behavior changes)
- [ ] Unit tests for ConfigManager + FramePipeline pass in CI (no webcam)
- [ ] No per-frame allocations in the hot path (eyeball the profiler under F1)

---

## Milestone 2 — Vision Layer

### Objectives
Introduce the **perception layer**. MediaPipe lives *only* in `vision/`. Hand
and pose trackers wrap it and emit our own plain dataclasses (`HandResult`,
`PoseResult`), so nothing downstream ever imports MediaPipe. Landmark→pixel
geometry utils are added and unit-tested.

### Files to create / modify
```
animevision\
├── vision\
│   ├── __init__.py
│   ├── base_tracker.py
│   ├── hands.py
│   └── pose.py
├── utils\
│   └── geometry.py                 (landmark→pixel, angle, distance)
└── ui\
    ├── __init__.py
    └── debug_overlay.py            (F1: draws landmarks + counts)

animevision\app.py                  (modify: instantiate trackers, honor needs_* later)
config\default.yaml                 (add vision.* thresholds)
```

### Classes & key methods
```python
# vision/base_tracker.py  (PF3 — generic tracker contract)
R = TypeVar("R")
class BaseTracker(Protocol[R]):
    def update(self, ctx: FrameContext) -> R: ...

@dataclass
class Landmark:
    x: float; y: float; z: float; visibility: float = 1.0

# vision/hands.py
@dataclass
class HandResult:
    landmarks: list[Landmark]      # 21
    handedness: str                # "Left" | "Right"
    wrist_pixel: tuple[int, int]
    confidence: float
    detected: bool

class HandTracker(BaseTracker[list[HandResult]]):
    """Returns ALL detected hands (0, 1, or 2). Empty list when none found (PF2)."""
    def __init__(self, max_num_hands: int = 2, min_detection_conf: float = 0.6) -> None: ...
    def update(self, ctx: FrameContext) -> list[HandResult]: ...

# vision/pose.py
@dataclass
class PoseResult:
    landmarks: list[Landmark]      # 33
    detected: bool

class PoseTracker(BaseTracker[PoseResult]):
    def update(self, ctx: FrameContext) -> PoseResult: ...

# utils/geometry.py  (pure functions)
def landmark_to_pixel(lm: Landmark, width: int, height: int) -> tuple[int, int]: ...
def angle_between(a, b, c) -> float: ...                       # degrees at vertex b
def distance(a, b) -> float: ...
def fingers_extended(hand: HandResult) -> list[bool]: ...      # per-finger flags

# ui/debug_overlay.py
class DebugOverlay:
    def draw(self, frame, hands: list[HandResult], pose: PoseResult | None) -> None: ...
```

### Expected output
- With `F1` on: dots appear on your hand(s) and body in the window; a chip
  reads `Hands: 1 · Pose: detected`.
- Cover the camera → chips show `Hands: 0 · Pose: —`, no crash.
- The downstream code (App, HUD) consumes `HandResult`/`PoseResult` and **never
  imports `mediapipe`**. (Search the repo: `grep -rn "mediapipe" animevision/`
  should only return hits inside `vision/`.)

### Testing checklist
- [ ] `tests/test_geometry.py` — `landmark_to_pixel`, `angle_between`,
      `distance`, `fingers_extended` all covered with synthetic data
- [ ] `tests/test_hands_fixture.py` — feed a saved image, assert `detected=True`
      and 21 landmarks (no webcam)
- [ ] Manual: landmarks track smoothly at the configured FPS
- [ ] Manual: `grep -rn "import mediapipe" animevision/` returns only `vision/*`
- [ ] `ruff check .` and `pytest` green

### Common mistakes
- **Importing MediaPipe outside `vision/`.** This breaks the adapter pattern.
  Reviewers reject it.
- **Returning `None` when no hand is found.** Return a Null-Object
  (`HandResult(detected=False, landmarks=[], …)`) — see `ARCHITECTURE.md` §15.
- **Normalized vs pixel coords confusion.** MediaPipe gives normalized [0,1];
  convert via `landmark_to_pixel` before any drawing.
- **Running both trackers unconditionally.** (Honoring `needs_hands/needs_pose`
  comes at M5, but design now so it's a one-line change later.)
- **Drawing landmarks in production code.** Only the `DebugOverlay` draws them,
  and only when `F1` is on.

### Definition of Done
- [ ] `vision/` package with `hands.py`, `pose.py`, `base_tracker.py`
- [ ] `HandResult` / `PoseResult` dataclasses used everywhere downstream
- [ ] `utils/geometry.py` fully unit-tested
- [ ] `DebugOverlay` shows landmarks under `F1`
- [ ] MediaPipe imports confined to `vision/` (verified by grep)
- [ ] Camera-drop still recovered gracefully

---

## Milestone 3 — Gesture Engine

### Objectives
Turn landmarks into **intents**. The gesture engine is pure logic — no drawing,
no MediaPipe — and is therefore the most testable component in the project. We
ship 4 starter gestures: `PALM_OPEN`, `FIST`, `PINCH`, `POINT`.

### Files to create / modify
```
animevision\
└── core\
    └── gesture_engine.py

config\default.yaml                 (gestures.* thresholds)
tests\
└── test_gesture_engine.py
```

### Classes & key methods
```python
# core/gesture_engine.py
class GestureEvent(Enum):
    PALM_OPEN   = auto()
    FIST        = auto()
    PINCH       = auto()
    POINT       = auto()

class GestureEngine:
    def __init__(self, config: ConfigManager) -> None: ...
    def evaluate(self, hands: list[HandResult],       # PF2: list, not optional single
                       pose: PoseResult | None) -> list[GestureEvent]: ...
```

### Gesture definitions (config-driven thresholds)
- `PALM_OPEN`: all 5 fingers extended.
- `FIST`: no fingers extended.
- `PINCH`: thumb tip ↔ index tip distance < threshold.
- `POINT`: index extended, others curled.

### Expected output
- Under `F1`, a chip shows the current gesture(s), e.g. `Gesture: PINCH`.
- Hold a fist → `FIST` shows; open hand → `PALM_OPEN` shows; transitions feel
  responsive (<100 ms lag).
- No gesture flicker when holding steady (debounce if needed).

### Testing checklist
- [ ] `tests/test_gesture_engine.py` — for each gesture, construct a synthetic
      `HandResult` and assert the correct `GestureEvent` is returned
- [ ] Edge cases: `hand=None`, `hand.detected=False`, ambiguous hand poses
- [ ] Manual: each of the 4 gestures recognized reliably
- [ ] Manual: no false triggers when hand is partially out of frame
- [ ] `ruff check .` and `pytest` green

### Common mistakes
- **Hardcoding thresholds in Python.** They live in `gestures.*` config.
- **Drawing inside the engine.** Forbidden — it's pure logic.
- **No debounce → flicker.** A gesture should be stable for N ms before firing.
- **Returning a single gesture when multiple can coexist** (e.g. `POINT` +
  `PINCH`-ish). Return a `list`.
- **Coupling to MediaPipe types.** Only our dataclasses cross this boundary.

### Definition of Done
- [ ] `GestureEngine.evaluate` returns correct events for all 4 gestures
- [ ] Unit tests pass in CI (no webcam, no MediaPipe needed)
- [ ] HUD/debug overlay shows the live gesture
- [ ] All thresholds configurable via YAML

---

## Milestone 4 — Renderer + Audio + Animation Kickoff

### Objectives
Stand up the visual + audio output layer: the RGBA overlay engine, the particle
pool, the audio manager, and the seed of the animation module (easing +
tweens). Still no power — but pressing a key now spawns particles and plays a
sound, proving every output subsystem works.

### Files to create / modify
```
animevision\
├── renderer\
│   ├── effect_engine.py            (modify: real alpha compositing)
│   ├── particles.py
│   └── effects\
│       ├── __init__.py
│       ├── glows.py
│       └── beams.py                (used heavily at M6)
├── core\
│   └── audio.py                    (PF11 — Pygame mixer wrapper, preloaded cache)
├── animation\
│   ├── __init__.py
│   ├── controller.py
│   └── keyframes.py
└── utils\
    └── easing.py
```

### Classes & key methods
```python
# renderer/effect_engine.py
class EffectEngine:
    def __init__(self, size: tuple[int, int]) -> None: ...
    overlay_rgba: np.ndarray
    def clear_overlay(self) -> None: ...
    def compose(self, frame_bgr: np.ndarray) -> np.ndarray: ...

# renderer/particles.py
@dataclass
class ParticleConfig: ...                  # pos, vel, life, color, size, fade

class ParticleSystem:
    def __init__(self, max_particles: int) -> None: ...
    def spawn(self, cfg: ParticleConfig) -> None: ...
    def update(self, dt: float) -> None: ...
    def draw(self, overlay_rgba: np.ndarray) -> None: ...

# renderer/effects/glows.py
def radial_glow(overlay_rgba, center, radius, color, intensity) -> None: ...

# renderer/effects/beams.py
def draw_energy_beam(overlay_rgba, start, end, width, color, core_intensity=1.0) -> None: ...

# core/audio.py  (PF11 — moved from audio/ package to core/)
class AudioManager:
    def load(self, name: str, path: str) -> None: ...
    def play(self, name: str) -> None: ...
    def stop(self, name: str) -> None: ...
    def set_volume(self, name: str, vol: float) -> None: ...

# animation/controller.py
class Tween: ...
class AnimationController:
    def start(self, tween: Tween) -> None: ...
    def update(self, dt: float) -> None: ...

# utils/easing.py
def ease_out_cubic(t: float) -> float: ...
def ease_in_out_cubic(t: float) -> float: ...
```

### Expected output
- Press `SPACE`: particles burst at the screen center, fade over ~1s, and a
  sound plays. No FPS drop.
- Beam + glow helpers visibly produce alpha-blended output when called from a
  temporary debug trigger.
- An `AnimationController` tween smoothly moves a debug dot across the screen
  using `ease_out_cubic`.

### Testing checklist
- [ ] `tests/test_particle_system.py` — spawn N, update, assert count ≤ cap;
      particles expire after `life`
- [ ] `tests/test_easing.py` — endpoints (t=0 → 0, t=1 → 1), monotonic where
  expected
- [ ] Manual: particle burst looks smooth, no stutter
- [ ] Manual: audio is non-blocking (burst still animates while sound plays)
- [ ] Manual: overlay compositing shows transparency (no black boxes)
- [ ] `ruff check .` and `pytest` green

### Common mistakes
- **Allocating the overlay each frame.** Once, in `__init__`.
- **Particles as a Python list that grows forever.** Use a fixed-capacity pool;
  recycle dead slots.
- **Loading the sound on every play.** Preload in `AudioManager.load`.
- **Alpha blending done by hand per pixel.** Use `cv2.addWeighted` or NumPy
  broadcasting on the RGBA overlay.
- **Animations keyed on frame count.** All motion multiplies `dt`.
- **`pygame.mixer.init()` failing silently on some Windows setups.** Log
  warnings, keep the app alive without sound.

### Definition of Done
- [ ] `EffectEngine` composites a transparent RGBA overlay onto the BGR frame
- [ ] `ParticleSystem` respects a cap, expires particles, causes no leaks
- [ ] `AudioManager` plays preloaded sounds non-blocking
- [ ] `effects/glows.py` + `effects/beams.py` produce visibly correct output
- [ ] `animation/` + `utils/easing.py` drive a smooth tween
- [ ] All of the above tested; CI green

---

## Milestone 5 — Power Framework

### Objectives
This is the architecture's load-bearing milestone. Deliver `BasePower`,
`PowerContext`, the auto-discovery `registry`, and a fully commented `_template`
power. After this, **adding a power never touches `core/`**.

### Files to create / modify
```
animevision\
├── powers\
│   ├── __init__.py
│   ├── base_power.py
│   ├── power_context.py
│   ├── registry.py
│   └── _template\
│       ├── __init__.py
│       ├── power.py
│       ├── gestures.py
│       ├── config.yaml
│       └── README.md
├── core\
│   └── power_manager.py
└── ui\
    └── power_selector.py            (number-key switching)

config\powers.yaml
```

### Classes & key methods
```python
# powers/base_power.py  (PF7 — API versioning added)
ENGINE_API_VERSION: int = 1

class BasePower(ABC):
    name: str = "base"
    display_name: str = "Base Power"
    version: str = "0.1.0"
    min_api: int = 1                  # PF7 — must be <= ENGINE_API_VERSION
    needs_hands: bool = True
    needs_pose: bool = False
    def setup(self, ctx: PowerContext) -> None: ...
    def teardown(self) -> None: ...
    def update(self, frame_ctx, hands: list, pose, dt) -> None: ...  # PF2: hands is list
    def draw(self, overlay_rgba) -> None: ...
    def on_trigger(self) -> None: ...
    def on_release(self) -> None: ...
    def status(self) -> dict: ...

# powers/power_context.py  (PF4 — events added; PF11 — audio from core/)
@dataclass
class PowerContext:
    config: ConfigManager
    assets: AssetLoader
    audio: AudioManager              # from core.audio (PF11)
    particles: ParticleSystem
    effects: EffectsAPI
    animation: AnimationController
    events: EventBus                # PF4 — powers may publish events
    frame_size: tuple[int, int]

# powers/registry.py  (PF6 — fault-tolerant discovery; PF7 — API version check)
class PowerRegistry:
    def discover(self) -> dict[str, type[BasePower]]: ...
        # Per-folder try/except (PF6)
        # Reject if power.min_api > ENGINE_API_VERSION (PF7)
        # Reject duplicates
    def create(self, name: str, ctx: PowerContext) -> BasePower: ...

# core/power_manager.py  (PF6 — fault isolation on every call)
class PowerManager:
    active: BasePower
    failure_counts: dict[str, int]   # PF6
    def __init__(self, registry: PowerRegistry, ctx: PowerContext, enabled: list[str]) -> None: ...
    def switch(self, name: str) -> None: ...
    def dispatch_events(self, events: list[GestureEvent]) -> None: ...
    def update(self, ctx, hands: list[HandResult], pose, dt) -> None: ...  # PF2
    def draw(self, overlay_rgba) -> None: ...
    # Every call above wraps the active power in try/except (PF6):
    #   increment failure counter, log WARNING, auto-disable after N failures.
```

### Expected output
- App starts with `_template` power active (a soft glow follows the index
  fingertip).
- Press `1` → switches to `_template` (or its visible variant). HUD shows the
  active power's `display_name`.
- Adding a new folder under `powers/` (e.g. copy `_template` → `dummy`) and
  enabling it in `config/powers.yaml` makes it appear — **no edits to `core/`**.
- A power with `needs_pose=True, needs_hands=False` causes pose tracking to run
  and hand tracking to be skipped (verified via perf overlay).

### Testing checklist
- [ ] `tests/test_registry.py` — discover finds `_template`; skips `_`-prefixed
- [ ] `tests/test_power_manager.py` — `switch()` calls `teardown` on old +
      `setup` on new
- [ ] `tests/test_powers/test_template_power.py` — fake hand → glow is drawn
      (overlay alpha non-zero near fingertip)
- [ ] Manual: number keys switch active power, HUD updates
- [ ] Manual: `needs_hands/needs_pose` honored (check perf overlay)
- [ ] `ruff check .` and `pytest` green

### Common mistakes
- **Letting a power import the camera or `cv2.VideoCapture`.** Forbidden — see
  `ARCHITECTURE.md` §9.5.
- **Forgetting `teardown` on switch.** Old power's particles/state leak.
- **Registry finding the wrong class** (e.g. a helper base in the same file).
  Pick the class that *directly* subclasses `BasePower` and is not abstract.
- **Not skipping `_template` in discovery.** It's a template, not a real power
  (or expose it deliberately under a debug flag — pick one and document it).
- **`PowerContext` growing without restraint.** Every addition is a deliberate
  API change; update `ARCHITECTURE.md` §10 with it.

### Definition of Done
- [ ] `BasePower` + `PowerContext` + `PowerRegistry` + `PowerManager` working
- [ ] `_template` power runs end-to-end (gesture → glow → overlay)
- [ ] Adding a power folder requires zero `core/` edits (proven by doing it)
- [ ] Number-key power switching works, HUD reflects active power
- [ ] `needs_hands` / `needs_pose` flags gate tracker execution
- [ ] Unit + integration tests green in CI

---

## Milestone 6 — Web Shooter (first real power)

### Objectives
The moment the project "feels alive." A full vertical slice through every
subsystem: hand → gesture → trigger → beam + particles + sound. Validates the
framework with the simplest possible effect.

### Files to create / modify
```
animevision\powers\web_shooter\
├── __init__.py
├── power.py
├── gestures.py
├── config.yaml
└── README.md

assets\
├── sounds\web_shooter\*.wav
└── textures\web_shooter\*.png        (optional beam sprite)

config\powers.yaml                    (enable web_shooter, assign keybind)
tests\test_powers\test_web_shooter.py
```

### Classes & key methods
```python
# powers/web_shooter/power.py
class WebShooterPower(BasePower):
    name = "web_shooter"
    display_name = "Spider-Man Web Shooter"
    needs_hands = True
    needs_pose = False
    def setup(self, ctx: PowerContext) -> None: ...
    def update(self, frame_ctx, hands: list[HandResult], pose, dt) -> None: ...  # PF2
    def draw(self, overlay_rgba) -> None: ...
    def on_trigger(self): ...          # spawn beam + particles + sound
```

### Behavior
- **Trigger:** `PINCH` (thumb–index) or `PALM_OPEN` (configurable).
- **Beam:** from wrist pixel toward the direction the index finger points,
  using `effects/beams.draw_energy_beam`.
- **Particles:** sparks at the wrist on trigger, drifting residue along the
  beam, via `ctx.particles`.
- **Sound:** `web_shooter/shoot.wav` via `ctx.audio.play`.
- **Cooldown:** configurable; prevents spam.

### Expected output
- Pinch → a web/beam shoots from your wrist with sparks and a sound.
- Rapid pinches respect cooldown.
- Switching away from Web Shooter stops all its particles (teardown cleans up).

### Testing checklist
- [ ] `tests/test_powers/test_web_shooter.py` — `on_trigger` with fake hand
      sets internal state; `draw` writes to overlay
- [ ] Cooldown enforced (rapid triggers don't stack infinitely)
- [ ] Manual: visually convincing, runs at target FPS
- [ ] Manual: teardown leaves no lingering particles
- [ ] `ruff check .` and `pytest` green

### Common mistakes
- **Reaching into `core/` or the camera.** Use `PowerContext` only.
- **Hardcoding beam color/length.** Put them in `web_shooter/config.yaml`.
- **Spawning particles unboundedly during a sustained gesture.** Cap per
  trigger.
- **Loading the sound in `on_trigger`.** Preload in `setup`.
- **Drawing on the raw frame.** Overlay only.

### Definition of Done
- [ ] Web Shooter fully functional as a plugin folder
- [ ] Zero changes to `core/`, `vision/`, `renderer/` (the architectural prize)
- [ ] Cooldown + sound + particles + beam all working
- [ ] Tests cover trigger logic; manual demo recorded
- [ ] Power folder has a README with a demo gif

---

## Milestone 7 — Kamehameha

### Objectives
Prove the framework generalizes to a **stateful, time-based** power. Introduces
a charge-up phase using `animation/`, a two-hand pose requirement, and a
sustained beam — all patterns the harder powers will reuse.

### Files to create
```
animevision\powers\kamehameha\
├── __init__.py
├── power.py                          (state machine: IDLE → CHARGING → FIRING → RECOVER)
├── gestures.py
├── config.yaml
└── README.md

assets\sounds\kamehameha\*.wav
assets\textures\kamehameha\*.png      (charge aura, beam core)
```

### Behavior & state machine
```
IDLE ──(TWO_HAND_CHARGE held)──► CHARGING ──(charge full + release)──► FIRING
 ▲                                                                  │
 └──────────────────────────── RECOVER ◄────────────────────────────┘
```
- **PF2 payoff:** Kamehameha is the first two-handed power. `HandTracker` returns
  `list[HandResult]` (0, 1, or 2 hands). The power checks `len(hands) >= 2` to
  enter CHARGING — no API change needed because PF2 was adopted at M2.
- **CHARGING:** an `AnimationController` tween grows an aura at the palms;
  `status()` returns `{"charge": 0.0–1.0}` for the HUD.
- **FIRING:** sustained beam from between the palms; particles stream along it.
- Uses `needs_pose=True` for torso orientation (optional) and `needs_hands=True`.

### Expected output
- Cup both hands → aura charges over ~1.5s (progress visible in HUD).
- Thrust hands forward → beam fires with sound; recovers; can't immediately
  re-fire (cooldown).

### Testing checklist
- [ ] State transitions unit-tested (fake gestures drive IDLE→CHARGING→FIRING)
- [ ] `status()` returns sensible charge value
- [ ] Manual: charge tween is smooth (`ease_in_out`), no flicker
- [ ] Manual: teardown during FIRING cleans state and particles
- [ ] CI green

### Common mistakes
- **State stored in module globals** instead of on `self`. Always instance state.
- **Charge tween not `dt`-driven.** Charges at different speeds on different
  machines.
- **Skipping RECOVER**, allowing instant re-fire.
- **Two-hand detection too strict** (slight wobble cancels charge). Tune
  thresholds; consider hysteresis.

### Definition of Done
- [ ] Full state machine working with smooth animation
- [ ] Charge progress shown in HUD
- [ ] Tests cover transitions; demo gif in README
- [ ] No core changes

---

## Milestone 8 — Magic Drawing

### Objectives
Introduce a **persistent** effect — a trail that stays on screen. This forces a
new capability: an off-screen paint surface owned by the power, composited each
frame. Establishes the pattern for future persistent effects (runes, seals).

### Files to create
```
animevision\powers\magic_drawing\
├── __init__.py
├── power.py                          (owns a persistent RGBA canvas)
├── gestures.py                       (POINT to draw, FIST to clear)
├── config.yaml
└── README.md
```

### Behavior
- `POINT` → fingertip paints a glowing stroke onto the power's private canvas.
- `FIST` → clears the canvas (with a fade tween).
- Canvas persists across frames (not cleared each tick); power draws it onto
  the overlay during `draw`.

### Expected outcome & DoD
- Draw in the air with your index finger; strokes stay; fist clears.
- Canvas sized to `frame_size` from `PowerContext`; allocated once in `setup`.
- Tested: stroke appears on canvas after `update`; clear resets it.
- No core changes.

### Common mistakes
- **Allocating the canvas per frame.** Once, in `setup`.
- **Drawing onto the shared overlay and having it cleared by `EffectEngine`.**
  Persistent state lives on the power's own canvas, blitted each `draw`.
- **No smoothing on the stroke** → jagged lines. Interpolate between frames.

---

## Milestone 9 — Polish + Recording

### Objectives
Make the project **portfolio-ready**: one-button recording, screenshot, gif
export, a polished power selector, README with gifs, and the
`docs/adding_a_power.md` tutorial. This is where "demoable" becomes
"shareable."

### Files to create / modify
```
animevision\
├── recording\
│   ├── __init__.py
│   ├── video_recorder.py            (F12 → mp4 via cv2.VideoWriter)
│   ├── gif_exporter.py              (short loops for socials)
│   └── screenshot.py                (F11 → png)
├── renderer\hud\power_selector.py   (modify: visual menu)
└── ui\help_screen.py                (H → controls overlay)

docs\
├── adding_a_power.md
└── images\*.gif

README.md                            (full rewrite: gifs, install, controls)
```

### Classes & key methods
```python
# recording/video_recorder.py
class VideoRecorder:
    def start(self, path: str, size, fps: int) -> None: ...
    def write(self, frame: np.ndarray) -> None: ...
    def stop(self) -> None: ...

# recording/screenshot.py
def save_screenshot(frame: np.ndarray, path: str) -> None: ...

# recording/gif_exporter.py
class GifExporter:
    def start(self, path: str, size, duration_s: float) -> None: ...
    def write(self, frame: np.ndarray) -> None: ...
    def stop(self) -> None: ...      # encodes via imageio/PIL
```

### Behavior
- `F12` toggles mp4 recording; red dot appears in HUD while recording; file
  lands in `data/recordings/`.
- `F11` saves a screenshot to `data/screenshots/`.
- `H` shows a controls overlay.
- README has at least 2 gifs (Web Shooter + Kamehameha).

### Testing checklist & DoD
- [ ] Recorder produces a playable mp4; no FPS drop while recording
- [ ] Screenshot saves a correct png
- [ ] Power selector UI lists enabled powers with keybinds
- [ ] `docs/adding_a_power.md` walks through copying `_template` end-to-end
- [ ] README: install steps, controls, gifs, architecture pointer
- [ ] CI green

### Common mistakes
- **`cv2.VideoWriter` fourcc/fps mismatch** → unplayable file. Validate on your
  OS; document the working fourcc.
- **Recording at the wrong resolution.** Match `frame_size`.
- **Forgetting to flush/close the writer on exit** → corrupted mp4.
- **Gif exporter producing huge files.** Cap duration + downscale.

---

## Milestone 10 — Stretch Goals

Order is suggestive, not prescriptive. Each is its own PR and may add a new
package or a new tracker.

### 10a — Pose-only powers: Thunder Breathing, Domain Expansion
- Pure `needs_pose=True` powers. Domain Expansion uses a full-screen effect
  (shockwave + tint) — likely requires z-ordering groundwork for stacked
  overlays.

### 10b — Object detection: `vision/object_detection.py` (YOLO/ONNX)
- New tracker behind a feature flag; heavy dep optional (`pip install
  animevision[vision-yolo]` style extra). Never required for base install.

### 10c — Intelligence layer: `ai/`
```
ai\
├── narration.py     scene description
├── assistant.py     Iron-Man-assistant responses
├── speech.py        voice commands (STT)
└── llm.py           LLM client wrapper
```
- All network/LLM calls behind flags. The core loop never blocks on them.

### 10d — FastAPI stats server
- Optional `/stats` endpoint exposing FPS, active power, gesture. Read-only.

### 10e — Cooperative power stacking
- Multiple powers active simultaneously. Requires z-ordering, overlay
  contention policy, and gesture conflict resolution. **Do not bolt on** —
  plan as its own milestone with an architecture addendum.

### DoD for stretch
- Each stretch item: PR-sized, documented, behind a flag if heavy, and does
  not regress M0–M9 DoD items.

---

## Cross-cutting Conventions

These apply to **every** milestone. Don't re-derive them each time.

### Code
- Target Python 3.11; `from __future__ import annotations` at module top.
- PEP 8, line length 100, `ruff` enforced.
- Type-hint all public signatures; `dataclass` for value objects.
- No magic numbers — YAML config (`ARCHITECTURE.md` §14).
- Config validated by Pydantic v2 models at startup (`ARCHITECTURE.md` §14.6, PF9).
- Soft file-size ceiling: 250 lines (`ARCHITECTURE.md` §13).

### The hot path (every milestone touches it)
- Pre-allocate buffers; no per-frame allocation.
- `dt`-driven animation; never frame-count.
- Honor `needs_hands` / `needs_pose` to skip unused trackers.
- Vectorize with NumPy/OpenCV; no per-pixel Python loops.

### Boundaries (immutable)
- MediaPipe imported only in `vision/`.
- Powers draw only to the RGBA overlay, never the raw frame.
- Powers never touch the camera, never import another power.
- `core/` never imports a specific power by name.

### Tests
- Pure logic must be unit-tested; CI runs without webcam/GPU.
- Tests mirror source layout under `tests/`.
- Use synthetic `HandResult` / `PoseResult` fixtures — never a live camera.

### Git (per milestone)
- One branch: `feature/M<n>-<topic>` or `feature/<power-name>`.
- Conventional Commits: `feat(camera): …`, `feat(powers): add web_shooter`.
- `main` stays runnable; CI green on every merge.
- One PR per milestone or per power — focused, reviewable.

### Documentation
- Each power folder ships a `README.md` with a demo gif.
- Behavior changes update `ARCHITECTURE.md` §7 (contracts) in the same PR.
- Tunables added to a power also appear in its `config.yaml` with comments.

### Performance budget
- Stable 30 fps at 1280×720 with one active power on a mid-range laptop.
- `PerformanceMonitor` (F1) shows per-stage times; fix the slowest stage first.

---

## Document Changelog

| Version | Date | Change |
|---|---|---|
| v1.0 | 2026-07-05 | Initial implementation guide. M0–M10 detailed with files, classes, methods, expected output, tests, common mistakes, and Definition of Done. Cross-cutting conventions and pre-flight checklist included. |
| v1.1 | 2026-07-05 | Applied DESIGN_REVIEW Priority Fixes PF1–PF12. M0: added `core/events.py`, `core/app_state.py`, `AGENTS.md`, `LICENSE`. M1: added `--demo` flag, `FakeCamera`, `tests/fixtures/`, `conftest.py`, Pydantic config validation. M2: `HandTracker.update() -> list[HandResult]`, generic `BaseTracker[R]`. M3: `GestureEngine.evaluate(hands: list, …)`. M4: `core/audio.py` replaces `audio/` package. M5: `ENGINE_API_VERSION` + `min_api` versioning, fault isolation in `PowerManager`, `PowerContext.events` field. M6/M7: `hands: list[HandResult]` cascaded. **No milestones added or removed — only approved PF improvements.** |
