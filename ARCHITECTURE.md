# AnimeVision AI — Engineering Handbook (`ARCHITECTURE.md`)

> **This document is the single source of truth for the project.**
> Every contribution — human or AI — must follow it. If you are an AI agent
> (ZCode, Codex, Copilot, or other) onboarded to this repo, **read this file
> first and follow it strictly.** If anything in code contradicts this file,
> the code is wrong (or this file is outdated — open an issue).

**Status:** v1.0 · Living document · Last updated 2026-07-05

---

## Table of Contents

1. [How to Use This Document](#1-how-to-use-this-document)
2. [Project Vision](#2-project-vision)
3. [Design Philosophy & Principles](#3-design-philosophy--principles)
4. [System Architecture & Data Flow](#4-system-architecture--data-flow)
5. [Folder Structure](#5-folder-structure)
6. [Module Responsibilities](#6-module-responsibilities)
7. [Core Subsystem Contracts](#7-core-subsystem-contracts)
8. [Design Patterns Catalog](#8-design-patterns-catalog)
9. [The Plugin Power System](#9-the-plugin-power-system)
10. [Power Interface & PowerContext](#10-power-interface--powercontext)
11. [Coding Standards](#11-coding-standards)
12. [Naming Conventions](#12-naming-conventions)
13. [File Size & Organization Rules](#13-file-size--organization-rules)
14. [Configuration Strategy](#14-configuration-strategy)
15. [Error Handling Strategy](#15-error-handling-strategy)
16. [Performance Guidelines](#16-performance-guidelines)
17. [Asset Management](#17-asset-management)
18. [Logging Strategy](#18-logging-strategy)
19. [Testing Strategy](#19-testing-strategy)
20. [Git Workflow & Branching Strategy](#20-git-workflow--branching-strategy)
21. [Commit Message Conventions](#21-commit-message-conventions)
22. [Contribution Guidelines](#22-contribution-guidelines)
23. [Dependency Policy](#23-dependency-policy)
24. [Roadmap & Milestones](#24-roadmap--milestones)
25. [Risks & Guardrails](#25-risks--guardrails)
26. [Glossary](#26-glossary)
27. [Document Changelog](#27-document-changelog)

---

## 1. How to Use This Document

| You are… | Read these sections first |
|---|---|
| A **student** learning the codebase | 2, 3, 4, 5, 11, 12 |
| An **AI agent** about to write code | 3, 5, 7, 9, 10, 11, 12, 15, 16 |
| A **contributor adding a power** | 5, 9, 10, 14, 22 + `docs/adding_a_power.md` |
| A **reviewer** | 11, 12, 13, 19, 20, 21 |
| A **maintainer** planning a refactor | 3, 8, 13, 25 |

**Golden rule:** When in doubt, prefer the option that keeps files small,
responsibilities singular, and the power plugin boundary intact.

---

## 2. Project Vision

**AnimeVision AI** is a webcam-driven computer-vision playground where users
trigger anime/superhero-style visual effects using hand gestures, pose
detection, and motion tracking.

It is **not** a script. It is a **modular, extensible, portfolio-grade open
source project**. The two success criteria are:

1. **A newcomer can add a new power by dropping one folder into `powers/`.**
2. **The core engine never imports a specific power by name.**

Everything else follows from these.

### Target powers (illustrative, not exhaustive)

Spider-Man Web Shooter · Kamehameha · Magic Drawing · Water/Flame Breathing ·
Zenitsu Thunder Breathing · Shadow Clone Jutsu · Infinity Gauntlet Snap ·
Iron Man HUD · Sukuna Domain Expansion.

### Tech stack

- **Python 3.11** (target — see §25 for why).
- **OpenCV** (camera, drawing, window).
- **MediaPipe** (perception).
- **NumPy** (frame/array math).
- **Pygame** (audio).
- **PyYAML** (config).
- **pytest** (tests).
- Optional later: SciPy, ONNX/YOLO, PyTorch, FastAPI.

---

## 3. Design Philosophy & Principles

### 3.1 The three guiding principles

1. **Separation of concerns.** *Perceiving the world* (vision), *deciding what
   to do* (gestures), and *drawing cool stuff* (renderer) are three distinct
   jobs. They live in different packages and never reach into each other's
   internals.
2. **Dependency injection over globals.** Subsystems receive what they need via
   constructors and a `PowerContext`. No module reads a global singleton.
3. **Small files, one job each.** No file should make a student scroll for ten
   minutes. ~250 lines is the soft ceiling; past that, split.

### 3.2 Derived rules (memorize these)

- **Powers never touch the camera or the raw frame.** They draw only to an RGBA
  overlay owned by the renderer.
- **Powers never import MediaPipe types.** The vision layer converts landmarks
  into our own plain dataclasses at the boundary.
- **Animations are `dt`-driven.** Never key animation on frame count.
- **All magic numbers live in YAML config**, never in Python.
- **One-way data flow per frame.** Inputs are read; outputs are drawn. No
  subsystem writes back upstream.
- **Allocate once, reuse always.** No per-frame `np.zeros` for the overlay, no
  per-frame list growth in particle loops.
- **Prefer pure functions in `utils/`.** They are the easiest to test and the
  hardest to misuse.
- **Fail soft, not silent.** A dropped frame logs a warning and the loop
  continues; the app never hard-crashes on a transient I/O error.

### 3.3 What we explicitly do NOT do (yet)

- No hot-reload of powers.
- No YAML-driven power manifests or sandboxing.
- No network/cloud calls from the core loop.
- No multithreaded rendering pipeline.
- No GUI framework (Qt/Tkinter). One OpenCV window is enough for v1.

These are deliberate constraints, not oversights. Each can be revisited at the
milestone that demands it.

---

## 4. System Architecture & Data Flow

### 4.1 The single source of data flow

```
                     ┌─────────────┐
                     │   Webcam    │
                     └──────┬──────┘
                            │ BGR frames
                            ▼
                     ┌─────────────┐
                     │  CameraMgr  │  core/   — owns the device, retries on drop
                     └──────┬──────┘
                            ▼
                     ┌──────────────┐
                     │ FramePipeline│  core/  — RGB + dt + frame_index, mirrors
                     └──────┬───────┘
                            │ FrameContext
              ┌─────────────┼─────────────┐
              ▼             ▼             ▼
        ┌──────────┐  ┌──────────┐  ┌──────────────┐
        │  vision/ │  │  vision/ │  │   vision/…   │   PERCEPTION LAYER
        │  hands   │  │  pose    │  │ (face/yolo…) │   (all MediaPipe lives here)
        └────┬─────┘  └────┬─────┘  └──────┬───────┘
             │             │               │
             └─────────────┴───────┬───────┘
                                   ▼
                          ┌─────────────────┐
                          │  GestureEngine  │  core/ — pure logic, no drawing
                          └────────┬────────┘
                                   │ GestureEvent[]
                                   ▼
                          ┌─────────────────┐    publishes   ┌──────────────┐
                          │   PowerManager  │──────────────►│   EventBus   │
                          │   (active power)│                │ core/events  │
                          └────────┬────────┘                └──────┬───────┘
                                   │ update() / draw()              │ subscribes
                                   ▼                                ▼
                          ┌─────────────────┐    uses    ┌──────────────────┐
                          │  Active Power   │───────────►│ renderer/effects │
                          │ (plugin folder) │───────────►│ renderer/particles│
                          └────────┬────────┘───────────►│ core/audio       │
                                   │          └─────────►│ animation/       │
                                   ▼                     └──────► ui/hud   │
                          ┌─────────────────┐                   (Recorder)│
                          │  EffectEngine   │  renderer/ — RGBA overlay    │
                          └────────┬────────┘                               │
                                   ▼                                        │
                          ┌─────────────────┐                                │
                          │   UI HUD +      │  renderer/hud + ui/ ◄──────────┘
                          │  PerfMonitor    │
                          └────────┬────────┘
                                   ▼
                          ┌─────────────────┐
                          │ cv2.imshow +    │
                          │ Recorder (opt)  │  recording/
                          └─────────────────┘
```

### 4.2 The rules this diagram encodes

> The active power is the **only** component that decides what effect to
> produce. Everything upstream feeds it information; everything downstream
> is a tool it may use. Data flows one way. The power never reaches back
> into the camera or the vision layer's internals.
>
> Cross-cutting consumers (Recorder, HUD, future `ai/` narration) **do not
> call into** the engine — they subscribe to the **EventBus**. This is what
> keeps `App` a thin Director instead of a God-object (PF4).

### 4.3 Layer summary

| Layer | Package(s) | Job | Knows about |
|---|---|---|---|
| **Capture** | `core.camera_manager`, `core.frame_pipeline` | Get frames, normalize | nothing downstream |
| **Perception** | `vision/` | Detect hands/pose/face/objects | only MediaPipe + our dataclasses |
| **Interpretation** | `core.gesture_engine` | Turn landmarks into intents | only our dataclasses |
| **Orchestration** | `core.app`, `core.app_state`, `core.power_manager` | Wire and run the loop; FSM guards transitions | all layers (shallow) |
| **Dispatch (cross-cutting)** | `core.events` | Typed pub/sub EventBus | producers & consumers (decoupled) |
| **Power** | `powers/` | Decide + describe an effect | PowerContext tools only |
| **Rendering** | `renderer/` | Draw + composite | overlay canvas + effects primitives |
| **Audio** | `core.audio` | Play sounds | nothing |
| **Presentation** | `ui/`, `core.performance_monitor` | HUD, menus | read-only state |
| **Capture-out** | `recording/` | Save mp4/gif/png | the final composited frame |
| **(future) Intelligence** | `ai/` | Narration, assistant, voice | reads events from the EventBus |

---

## 5. Folder Structure

The structure below is the **target**. Not every folder exists at M0 — but the
*layout* is fixed from day one so imports never need to change later.

```
animevision-ai/
├── README.md
├── ARCHITECTURE.md            ← YOU ARE HERE — the engineering handbook
├── AGENTS.md                  short onboarding file for AI coding agents (PF8)
├── LICENSE                    MIT (PF1)
├── pyproject.toml             PEP 621 project metadata
├── requirements.txt           pinned student-friendly deps
├── .gitignore
├── main.py                    entry point  →  python main.py
│
├── config/
│   ├── default.yaml           camera, resolution, FPS, debug flags
│   └── powers.yaml            enabled powers, keybinds, ordering
│
├── assets/
│   ├── sounds/                *.wav / *.mp3   (subfolder per power)
│   ├── textures/              particle sprites, beam glow PNGs (RGBA)
│   ├── hud/                   HUD overlay graphics
│   └── models/                (future) .onnx / .pt weights
│
├── data/                      RUNTIME output (gitignored)
│   ├── logs/
│   ├── screenshots/
│   └── recordings/
│
├── docs/
│   ├── architecture.md        plain-language overview (companion to this file)
│   ├── adding_a_power.md      step-by-step tutorial
│   ├── diagrams/              Mermaid diagrams (rendered in README) (PF12)
│   └── images/                README gifs/screenshots
│
├── scripts/                   developer helpers (download weights, make gif) (PF12)
│
├── tests/                     pytest, NO webcam required
│   ├── conftest.py            shared fixtures (FakeCamera, synthetic hands)
│   ├── fixtures/              saved frames/videos for deterministic CI (PF12)
│   │   ├── frames/            *.png / *.jpg sample frames
│   │   └── videos/            *.mp4 sample clips (replayed by FakeCamera)
│   ├── test_gesture_engine.py
│   ├── test_particle_system.py
│   ├── test_geometry.py
│   ├── test_app_state.py      App FSM transitions (PF5)
│   ├── test_events.py         EventBus pub/sub (PF4)
│   └── test_powers/           one test file per power's pure logic
│
└── animevision/               the importable Python package
    ├── __init__.py
    ├── app.py                 the Director — wires subsystems, runs the loop
    │
    ├── core/                  ORCHESTRATION & ENGINE (no anime logic here)
    │   ├── __init__.py
    │   ├── app_state.py       App-level FSM (STARTUP/RUNNING/PAUSED/...) (PF5)
    │   ├── events.py          typed EventBus / pub-sub (PF4)
    │   ├── camera_manager.py
    │   ├── frame_pipeline.py
    │   ├── gesture_engine.py
    │   ├── power_manager.py
    │   ├── config_manager.py
    │   ├── audio.py           Pygame mixer wrapper, preloaded cache (PF11)
    │   ├── asset_loader.py
    │   └── performance_monitor.py
    │
    ├── vision/                PERCEPTION LAYER — all MediaPipe lives here
    │   ├── __init__.py
    │   ├── base_tracker.py    common interface for trackers
    │   ├── hands.py           HandTracker  → HandResult
    │   ├── pose.py            PoseTracker  → PoseResult
    │   ├── face.py            (future) FaceTracker
    │   ├── object_detection.py (future) YOLO wrapper
    │   ├── segmentation.py    (future)
    │   └── holistic.py        (future) combined Hands+Pose+Face
    │
    ├── powers/                PLUGINS — one folder per power
    │   ├── __init__.py
    │   ├── base_power.py      the contract every power signs (§10)
    │   ├── power_context.py   the toolbox handed to each power
    │   ├── registry.py        auto-discovers power folders at startup
    │   ├── _template/         canonical, commented example to copy
    │   │   ├── __init__.py
    │   │   ├── power.py
    │   │   ├── gestures.py
    │   │   ├── config.yaml
    │   │   └── README.md
    │   ├── web_shooter/
    │   ├── kamehameha/
    │   └── …                  every future power = one new folder
    │
    ├── renderer/              DRAWING & COMPOSITING
    │   ├── __init__.py
    │   ├── effect_engine.py   owns the RGBA overlay, composites onto frame
    │   ├── particles.py       particle pool (spawn/update/draw/recycle)
    │   ├── effects/           reusable visual primitives
    │   │   ├── __init__.py
    │   │   ├── beams.py
    │   │   ├── glows.py
    │   │   ├── shockwave.py
    │   │   └── distortions.py
    │   └── hud/               on-screen overlays driven by app state
    │       ├── __init__.py
    │       ├── status_hud.py  FPS, active power, status chips
    │       └── power_selector.py
    │
    ├── animation/             TIME-BASED MOTION (introduced at M4/M7)
    │   ├── __init__.py
    │   ├── controller.py      AnimationController — schedules tweens
    │   ├── timeline.py        multi-track timelines (charge-ups, portals)
    │   └── keyframes.py       keyframe + easing curves
    │
    ├── recording/             EXPORT (introduced at M9)
    │   ├── __init__.py
    │   ├── video_recorder.py  F12 → mp4 via cv2.VideoWriter
    │   ├── gif_exporter.py    short gif loops for socials
    │   └── screenshot.py      png snapshot
    │
    ├── ui/                    NON-effect window UI (menus, help)
    │   ├── __init__.py
    │   ├── debug_overlay.py   F1 overlay (landmarks, gestures, perf graph)
    │   └── help_screen.py
    │
    └── utils/                 PURE FUNCTIONS — easiest to unit-test
        ├── __init__.py
        ├── geometry.py        landmark→pixel, angles, distances
        ├── drawing.py         cv2 drawing helpers (alpha-aware)
        ├── easing.py          smooth animation curves
        ├── color.py           color helpers (hsv, hex↔bgr)
        └── logger.py          one configured logger for the whole app
```

### 5.1 Why the four new top-level packages

These additions (vision, renderer, animation, recording, audio) come directly
from reviewer feedback during planning and reflect how the project will grow:

- **`vision/`** — Perception deserves its own home. `core/` must stay focused on
  *orchestration*. When YOLO, segmentation, and holistic arrive, they join
  `vision/` as siblings — `core/` never changes.
- **`renderer/`** — Drawing (overlay, particles, effects, HUD) is a distinct
  concern from running the app. Splitting it prevents `core/` from ballooning
  once we have 5+ effect primitives.
- **`animation/`** — Powers like Kamehameha charge-ups and Domain Expansion
  portals need timelines and easing. A dedicated module keeps that complexity
  out of individual power folders.
- **`recording/`** — One-button (F12) mp4/gif export is what makes this a
  portfolio project. Isolating it means it can be added/removed without
  touching the engine.
- **`audio/`** — Promoted from `core/` so its responsibility (sound) is named
  by its location, mirroring `vision/` and `recording/`.

---

## 6. Module Responsibilities

| Path | One-line responsibility | First appears |
|---|---|---|
| `main.py` | Bootstrap logging + config, then call `App().run()`. Nothing else. | M0 |
| `animevision/app.py` | The Director: owns the loop, wires subsystems, sets per-frame order. | M0 |
| `core/camera_manager.py` | Open webcam, read frames, handle resolution/FPS, retry on disconnect. | M1 |
| `core/frame_pipeline.py` | BGR↔RGB, resize, mirror, compute `dt`/`frame_index`/`timestamp`. | M1 |
| `core/gesture_engine.py` | Pure logic: tracking → `GestureEvent`s. No drawing. | M3 |
| `core/power_manager.py` | Load powers, hold active power, forward update/draw/events. | M5 |
| `core/config_manager.py` | Load YAML, merge defaults, typed `get()`. | M1 |
| `core/asset_loader.py` | Lazy cached loader for images/sounds/configs. | M1 |
| `core/performance_monitor.py` | FPS, per-stage timings, optional overlay. | M1 |
| `vision/base_tracker.py` | Common tracker interface; converts MP results to our dataclasses. | M2 |
| `vision/hands.py` | `HandTracker` → `HandResult`. | M2 |
| `vision/pose.py` | `PoseTracker` → `PoseResult`. | M2 |
| `renderer/effect_engine.py` | Owns RGBA overlay; composites powers' drawings with alpha. | M4 |
| `renderer/particles.py` | Particle pool: spawn, update, draw, recycle. | M4 |
| `renderer/effects/*.py` | Visual primitives (beams, glows, shockwaves). | M4+ |
| `renderer/hud/*.py` | Status HUD + power selector. | M1 / M9 |
| `animation/*.py` | Controller, timeline, keyframes, easing. | M4 / M7 |
| `core/audio.py` | Pygame mixer wrapper: preload, play, stop, volume (PF11). | M4 |
| `recording/*.py` | mp4/gif/png export behind hotkeys. | M9 |
| `powers/base_power.py` | The abstract contract — §10. | M5 |
| `powers/power_context.py` | Small bundle of references handed to each power. | M5 |
| `powers/registry.py` | Scan `powers/`, import `power.py`, register classes by `name`. | M5 |
| `powers/_template/` | Complete commented minimal power. Copy to make a new one. | M5 |
| `core/events.py` | Typed EventBus / pub-sub (PF4). | M0 |
| `core/app_state.py` | App-level FSM with guarded transitions (PF5). | M0 |
| `tests/fixtures/` | Saved frames/videos for deterministic CI (PF12). | M1 |
| `tests/conftest.py` | Shared fixtures incl. `FakeCamera` (PF10/PF12). | M1 |
| `AGENTS.md` | Short onboarding file for AI coding agents (PF8). | M0 |
| `ui/debug_overlay.py` | F1 overlay: landmarks, gestures, perf graph. | M2 |
| `utils/geometry.py` | Landmark→pixel, angles, distances — pure, unit-tested. | M2 |
| `utils/drawing.py` | cv2 helpers, alpha-aware. | M1 |
| `utils/easing.py` | Easing curves (also reused by `animation/`). | M4 |
| `utils/logger.py` | One configured logger for the whole app. | M0 |

---

## 7. Core Subsystem Contracts

Each subsystem has a narrow, documented API. **Subsystems may grow new private
code freely, but their public method signatures are a contract** — change them
only with a PR that updates this section.

### 7.1 CameraManager
```python
class CameraManager:
    def start(self) -> None: ...
    def read(self) -> np.ndarray | None: ...   # None on failure → loop retries
    def release(self) -> None: ...
```

### 7.2 FramePipeline
```python
@dataclass
class FrameContext:
    image_bgr: np.ndarray
    image_rgb: np.ndarray
    dt: float                 # seconds since previous frame
    frame_index: int
    timestamp: float

class FramePipeline:
    def process(self, raw: np.ndarray) -> FrameContext: ...
```
`dt` is the basis of all framerate-independent animation.

### 7.3 Vision trackers
```python
from typing import Protocol, TypeVar

@dataclass
class Landmark:
    x: float; y: float; z: float; visibility: float = 1.0

@dataclass
class HandResult:
    landmarks: list[Landmark]   # 21 points
    handedness: str             # "Left" | "Right"
    wrist_pixel: tuple[int, int]
    confidence: float
    detected: bool

@dataclass
class PoseResult:
    landmarks: list[Landmark]   # 33 points
    detected: bool

# Generic tracker contract (PF3): R is the tracker's result type.
R = TypeVar("R")

class BaseTracker(Protocol[R]):
    """Common interface every perception module implements.

    Generic in its result type so the type checker enforces that
    ``HandTracker.update() -> list[HandResult]`` and
    ``PoseTracker.update() -> PoseResult``.
    """
    def update(self, ctx: FrameContext) -> R: ...

class HandTracker(BaseTracker[list[HandResult]]):
    """Returns ALL detected hands (0, 1, or 2). Empty list when none found.

    Returning a list — not a single HandResult — is required so two-handed
    powers like Kamehameha (M7) work without a breaking API change (PF2).
    The Null-Object rule still holds: 'no hand' = empty list, never ``None``.
    """
    def __init__(self, max_num_hands: int = 2,
                       min_detection_conf: float = 0.6) -> None: ...
    def update(self, ctx: FrameContext) -> list[HandResult]: ...

class PoseTracker(BaseTracker[PoseResult]):
    def update(self, ctx: FrameContext) -> PoseResult: ...
```
**The vision layer is the only place MediaPipe is imported.** Everything
downstream consumes these dataclasses.

### 7.4 GestureEngine
```python
class GestureEvent(Enum):
    PALM_OPEN = auto()
    FIST = auto()
    PINCH = auto()
    POINT = auto()
    TWO_HAND_CHARGE = auto()
    # ...added as powers demand

class GestureEngine:
    def evaluate(self, hands: list[HandResult],
                       pose: PoseResult | None) -> list[GestureEvent]: ...
```
Stateless-ish and **pure** — feed it fake `HandResult`s in a test, assert on
the events. This is the most important testability seam in the project.
`hands` is a list (PF2): pass `[]` when no hands are detected; the engine
emits no hand-based gestures in that case.

### 7.5 EffectEngine (renderer)
```python
class EffectEngine:
    overlay_rgba: np.ndarray          # pre-allocated, frame-sized
    def clear_overlay(self) -> None: ...
    def compose(self, frame_bgr: np.ndarray) -> np.ndarray: ...  # alpha blend
```
The overlay is cleared every frame, drawn into by the active power + particles,
then alpha-composited onto the BGR frame. **This is how clean transparency works
without per-pixel hacks.**

### 7.6 ParticleSystem (renderer)
```python
class ParticleSystem:
    def spawn(self, cfg: ParticleConfig) -> None: ...
    def update(self, dt: float) -> None: ...
    def draw(self, overlay_rgba: np.ndarray) -> None: ...
```
Fixed-capacity pool, no per-frame allocation. Powers *describe* emissions;
the system owns physics, lifetime, fade.

### 7.7 AudioManager
```python
class AudioManager:
    def load(self, name: str, path: str) -> None: ...   # at startup
    def play(self, name: str) -> None: ...              # non-blocking
    def stop(self, name: str) -> None: ...
    def set_volume(self, name: str, vol: float) -> None: ...
```
Sounds are **preloaded** — never load inside the loop.

### 7.8 PowerManager
```python
class PowerManager:
    active: BasePower
    def switch(self, name: str) -> None: ...     # teardown old, setup new
    def dispatch_events(self, events: list[GestureEvent]) -> None: ...
    def update(self, ctx, hands: list[HandResult], pose, dt) -> None: ...
    def draw(self, overlay_rgba) -> None: ...
```
Only one power is active at a time in v1. Cooperative stacking is a later
milestone (see §25). **Fault isolation (PF6):** every call into the active
power's `update`/`draw`/event hooks is wrapped in `try/except`; a power that
raises is logged and **auto-disabled after N consecutive failures** (default
N=5) so one buggy plugin cannot crash the whole app. Disabled powers are
surfaced in the HUD and re-enabled on next switch.

### 7.9 ConfigManager
```python
class ConfigManager:
    def get(self, dotted_key: str, default=None): ...   # "camera.index"
```
Merges `default.yaml` ← overrides from `powers.yaml`. **No magic numbers in
code** — all tunables resolve through here.

### 7.10 PerformanceMonitor
```python
class PerformanceMonitor:
    def tic(self, stage: str) -> None: ...
    def toc(self, stage: str) -> None: ...
    def fps(self) -> float: ...
    def draw(self, frame) -> None: ...   # optional graph under F1
```

### 7.11 The main loop (`app.py`)
```
init subsystems
bus = EventBus()                   # PF4 — central pub/sub
fsm = AppStateMachine(bus)         # PF5 — guards state transitions, publishes StateChangedEvent
loop:
    if fsm.state is not RUNNING: idle / handle pause; continue
    raw = camera.read();            if raw is None: reconnect; bus.publish(CameraDroppedEvent()); continue
    ctx  = frame_pipeline.process(raw)
    hands = hand_tracker.update(ctx)      # list[HandResult] (PF2)
    pose  = pose_tracker.update(ctx)
    events = gesture_engine.evaluate(hands, pose)
    bus.publish(TrackingUpdateEvent(hands, pose, events))   # PF4: Recorder/HUD/ai subscribe
    power_manager.dispatch_events(events)
    power_manager.update(ctx, hands, pose, ctx.dt)
    effect_engine.clear_overlay()
    power_manager.draw(effect_engine.overlay_rgba)          # wrapped in try/except (PF6)
    particle_system.draw(effect_engine.overlay_rgba)
    out = effect_engine.compose(ctx.image_bgr)
    status_hud.draw(out); perf.draw(out)
    bus.publish(FrameReadyEvent(out))                       # PF4: Recorder writes here
    cv2.imshow(out)
    handle_keys() → bus.publish(KeyPressedEvent(key))       # Command pattern dispatches hotkeys
```

### 7.12 EventBus (`core/events.py`) — PF4
```python
@dataclass(frozen=True)
class Event:                          # base; subclasses add fields
    timestamp: float

@dataclass(frozen=True)
class TrackingUpdateEvent(Event):
    hands: list[HandResult]; pose: PoseResult | None; gestures: list[GestureEvent]

@dataclass(frozen=True)
class FrameReadyEvent(Event):
    frame: np.ndarray                 # the final composited BGR frame

@dataclass(frozen=True)
class KeyPressedEvent(Event):
    key: int

@dataclass(frozen=True)
class StateChangedEvent(Event):
    old: "AppState"; new: "AppState"

@dataclass(frozen=True)
class CameraDroppedEvent(Event): ...

class EventBus:
    def subscribe(self, event_type: type[Event],
                        handler: Callable[[Event], None]) -> None: ...
    def publish(self, event: Event) -> None: ...   # synchronous dispatch in v1
```
**Why:** decouples cross-cutting consumers (Recorder, HUD, future `ai/`
narration, perf alarms) from the engine. Producers publish; subscribers react.
`App` shrinks because new consumers no longer require edits to `App.run()`.
This is the cheapest available God-object prevention.

### 7.13 AppStateMachine (`core/app_state.py`) — PF5
```python
class AppState(Enum):
    STARTUP       = auto()
    RUNNING       = auto()
    PAUSED        = auto()
    DEBUG_OVERLAY = auto()    # orthogonal flag composed onto RUNNING
    RECORDING     = auto()    # orthogonal flag composed onto RUNNING
    SHUTTING_DOWN = auto()

class AppStateMachine:
    def __init__(self, bus: EventBus) -> None: ...
    @property
    def state(self) -> AppState: ...
    def transition(self, target: AppState) -> bool: ...   # only legal edges allowed
    def can(self, action: str) -> bool: ...               # guard: e.g. can("record")
```
**Why:** replaces a growing matrix of boolean flags (`debug_on`, `recording`,
`paused`…) with explicit, guarded, observable transitions. Each transition
publishes a `StateChangedEvent` on the bus, so the HUD/Recorder react without
being called directly. The legal-edge table is unit-tested (`test_app_state.py`).

---

## 8. Design Patterns Catalog

Patterns we deliberately use, with the reason each one earns its place:

| Pattern | Where | Why |
|---|---|---|
| **Director / Facade** | `app.py` | One object wires everything; the rest of the code stays decoupled. |
| **Pipeline** | `frame_pipeline.py`, the per-frame flow | Each stage transforms data and passes it on; easy to insert/remove stages. |
| **Adapter** | `vision/*.py` | Isolates MediaPipe's API behind our dataclasses so we can swap perception backends. |
| **Strategy** | `BasePower` subclasses | The active power is a swappable algorithm for "what effect to render." |
| **Plugin / Registry** | `powers/registry.py` | New powers discovered at runtime; core never imports them by name. |
| **Dependency Injection** | `PowerContext`, constructor args | No globals → testable, swappable, parallelizable. |
| **Object Pool** | `renderer/particles.py` | Reuse particle objects; avoid GC pressure in the hot loop. |
| **Observer / Pub-Sub** | `core/events.py` EventBus (PF4) | Cross-cutting consumers (Recorder, HUD, future `ai/`) subscribe to events instead of being called by `App`. Keeps the Director thin. |
| **Finite State Machine** | `core/app_state.py` (PF5) | App-level states (RUNNING/PAUSED/RECORDING/…) become guarded transitions, not a boolean flag matrix. |
| **Command** | hotkey handling (PF4) | Each key press becomes a `Command` object dispatched via `KeyPressedEvent`, replacing a growing `if/elif` switch in `App`. |
| **Dataclass DTOs** | `FrameContext`, `HandResult`, etc. | Stable, typed boundaries between layers. |
| **Template Method** | `BasePower` lifecycle | Subclasses override hooks; common flow is fixed. |
| **Null Object** | trackers return `detected=False` results (empty `list` for hands) | Downstream code has no `None` checks littering it. |
| **Fault Isolation Boundary** | `PowerManager.update/draw` (PF6) | try/except around every power call; misbehaving plugins are auto-disabled, never crash the app. |

**Anti-patterns to refuse in review:** God-object `App`, singleton globals,
callback hell, "just one more parameter" function signatures, deep inheritance
trees (composition wins).

---

## 9. The Plugin Power System

### 9.1 The promise

> Adding a power requires **zero changes to core code**. Drop a folder in
> `powers/`, implement `BasePower`, restart. Done.

### 9.2 Anatomy of a power folder

```
powers/web_shooter/
├── __init__.py        exports WebShooterPower
├── power.py           class WebShooterPower(BasePower): ...
├── gestures.py        which GestureEvents it consumes (declarative)
├── config.yaml        beam speed, color, cooldown    (optional)
└── README.md          short description + demo gif
```

### 9.3 Auto-discovery contract (`registry.py`)

1. On startup, list subfolders of `powers/` (skip names listed in the
   config key `powers.exclude`, which by default contains `_template`).
2. Import `<folder>.power` **inside a per-power `try/except`**: an import
   error in one power is logged and that power is skipped, not fatal (PF6).
3. Find the class subclassing `BasePower`.
4. Check `BasePower.min_api <= ENGINE_API_VERSION` (PF7). Powers declaring an
   incompatible API version are skipped with a clear `WARNING`.
5. Register it under its `.name` attribute; reject duplicate names.
6. Enable/disable per `config/powers.yaml`.

### 9.4 Lifecycle of a power within a session

```
registered ──switch_to()──► setup(ctx) ──per frame──► on_event* / update / draw
                                         │
                          switch_away() or app exit
                                         ▼
                                      teardown()
```

### 9.5 What a power may and may not do

| ✅ May | ❌ May not |
|---|---|
| Read `hands`, `pose`, `dt` from `update` args | Import `cv2.VideoCapture` or the camera |
| Draw to the `overlay_rgba` it receives | Mutate the raw BGR frame |
| Spawn particles via `ctx.particles` | Maintain its own particle pool |
| Play sounds via `ctx.audio` | Load sounds inside `update`/`draw` |
| Read its config via `ctx.config` | Hardcode tunables as literals |
| Use `ctx.effects.*` primitives | Reimplement glow/beam math inline |
| Use `ctx.animation` for timelines | Roll its own clock based on frame count |
| Keep internal state on `self` | Read or write another power's state |

**Fault isolation contract (PF6).** The `PowerManager` treats every power as
untrusted code at the call boundary:

- `setup`, `teardown`, `update`, `draw`, and gesture hooks are each wrapped in
  `try/except`.
- An exception increments that power's failure counter and logs a `WARNING`.
- When the counter exceeds `powers.fault_threshold` (default 5) within a
  rolling window, the power is **auto-disabled**: it is force-teardown'd,
  marked inactive, and surfaced in the HUD as *"disabled — see logs"*.
- Auto-disabled powers can be re-enabled by switching away and back (which
  resets the counter and re-runs `setup`).
- One bad power **must never** crash the app or affect other powers.

---

## 10. Power Interface & PowerContext

### 10.1 `BasePower` — the contract every power signs

```python
from abc import ABC

# Bumped on any change to BasePower / PowerContext / event contracts (PF7).
# Powers declare the minimum they were written against via ``min_api``.
ENGINE_API_VERSION: int = 1

class BasePower(ABC):
    # --- metadata (class-level) ---
    name: str          = "base"          # unique id; used by config & registry
    display_name: str  = "Base Power"    # shown in HUD/README
    version: str       = "0.1.0"         # the POWER's own version
    min_api: int       = 1               # engine API this power targets (PF7)
    needs_hands: bool  = True            # tells app which trackers to run
    needs_pose: bool   = False

    # --- lifecycle ---
    def setup(self, ctx: "PowerContext") -> None: ...
    def teardown(self) -> None: ...

    # --- per-frame ---
    def update(self, frame_ctx, hands: list, pose, dt) -> None: ...  # PF2: hands is a list
    def draw(self, overlay_rgba) -> None: ...

    # --- gesture hooks (optional overrides) ---
    def on_trigger(self) -> None: ...
    def on_release(self) -> None: ...

    # --- UI metadata ---
    def status(self) -> dict: ...        # e.g. {"charge": 0.8}
```

**API versioning (PF7).** The registry rejects any power whose `min_api` is
greater than the running `ENGINE_API_VERSION`, logging a clear message. This
prevents community plugins written against a future API from silently
misbehaving on an older engine, and lets us evolve `PowerContext` / `BasePower`
deliberately. Bump `ENGINE_API_VERSION` only when the contract changes in a
backward-incompatible way; document it in the §27 changelog.

### 10.2 Why the API is shaped this way

- **`update` vs `draw` split** → update logic can be unit-tested with fake
  tracking data; no window required.
- **Gestures delivered as events** (`on_trigger`) → powers stay declarative and
  don't poll gesture state every frame.
- **Draw only to RGBA overlay** → multiple effects can stack later, and the raw
  frame is never corrupted.
- **`needs_hands` / `needs_pose` flags** → the app skips expensive trackers
  when the active power doesn't need them (a pose-only power shouldn't pay for
  hand tracking).

### 10.3 `PowerContext` — the small toolbox handed to each power

```python
@dataclass
class PowerContext:
    config:    "ConfigManager"
    assets:    "AssetLoader"
    audio:     "AudioManager"          # from core.audio (PF11)
    particles: "ParticleSystem"
    effects:   "EffectsAPI"            # facade over renderer/effects/*
    animation: "AnimationController"
    events:    "EventBus"              # powers may publish (PF4) — read-only subscribe discouraged in v1
    frame_size: tuple[int, int]        # (width, height)
```

This is the **complete** surface a power may touch. If a power needs something
not in `PowerContext`, that is a signal to extend the context deliberately —
not to import a global.

> **ISP note (from DESIGN_REVIEW §3.3):** `PowerContext` is intentionally a
> "kitchen-sink" at v1 for simplicity. It is the documented tech-debt item most
> likely to be refactored: when a second capability is added that most powers
> don't use, split `PowerContext` into composed role interfaces
> (`AudioAware`, `ParticleAware`, `AnimationAware`). Do **not** do this
> preemptively — wait for the second capability to avoid speculative
> abstraction.

---

## 11. Coding Standards

### 11.1 Python version & style
- **Target Python 3.11.** Code must run unchanged on 3.11. Avoid 3.12+-only
  syntax so install friction stays low.
- Follow **PEP 8**. Configure your editor to enforce it.
- Use **`ruff`** for lint + format (fast, replaces flake8 + isort + black).
- Line length **100**.

### 11.2 Type hints
- **All public functions and method signatures must be type-hinted.**
- Use `from __future__ import annotations` at the top of modules for clean
  forward references.
- Prefer `dataclass` for value objects.

### 11.3 Imports
- Standard lib → third-party → local (`animevision.*`), separated by blanks.
- No `from x import *`.
- Avoid circular imports: if `vision` and `renderer` need a shared type, put it
  in `utils/` or a small `core/types.py`.

### 11.4 Docstrings
- Modules: one paragraph describing responsibility.
- Public classes/functions: Google-style docstring with `Args:` / `Returns:`
  when non-obvious.
- Trivial getters/setters: no docstring needed.

### 11.5 Mutability & purity
- `utils/` functions must be **pure** (no side effects, no I/O).
- Never mutate method arguments that you don't own, except documented buffers
  (e.g. `draw(overlay_rgba)` is allowed to write into the overlay).
- Prefer returning new values over in-place mutation in non-hot paths.

### 11.6 Numbers & magic values
- No magic numbers in logic. Names constants at module top **or** (preferred)
  move them to config YAML.

### 11.7 Comments
- Explain *why*, not *what*. The code already says what.
- Delete commented-out code before committing.

### 11.8 Error handling
See §15.

---

## 12. Naming Conventions

| Element | Convention | Example |
|---|---|---|
| Packages / modules | `snake_case` | `frame_pipeline`, `web_shooter` |
| Classes | `PascalCase` | `CameraManager`, `WebShooterPower` |
| Functions / methods | `snake_case` | `read_frame`, `evaluate` |
| Variables | `snake_case` | `frame_index`, `wrist_pixel` |
| Constants | `UPPER_SNAKE` | `DEFAULT_FPS`, `MAX_PARTICLES` |
| Private | leading underscore | `_compute_charge` |
| Type aliases | `PascalCase` | `Frame = np.ndarray` |
| Enums | `UPPER_SNAKE` members | `GestureEvent.PALM_OPEN` |
| Config keys | `snake_case`, dotted | `camera.index`, `powers.enabled` |
| Power `name` (registry id) | `snake_case`, unique | `web_shooter`, `kamehameha` |
| Files | `snake_case.py`, one class per file when large | `camera_manager.py` |

**Power class naming:** every power's main class ends in `Power`
(`WebShooterPower`, `KamehamehaPower`). The registry finds it by subclass, not
name, so this is convention not contract — but follow it.

---

## 13. File Size & Organization Rules

- **Soft ceiling: 250 lines per file.** Past that, ask whether the file has two
  jobs and split.
- **One primary class per file** when the class is non-trivial. Helpers may
  live alongside it.
- **No "utils dumps."** A `utils.py` with 40 functions is a smell; split into
  `utils/geometry.py`, `utils/drawing.py`, etc.
- **A power folder stays self-contained.** It may import from
  `animevision.core`, `animevision.renderer`, `animevision.utils`, and siblings
  in its own folder — never from another power.
- **Tests mirror source layout** under `tests/`.

---

## 14. Configuration Strategy

### 14.1 Two-file model
- `config/default.yaml` — engine-wide settings (camera, FPS, debug, paths).
- `config/powers.yaml` — which powers are enabled, their keybinds, ordering.
  At scale this file is split per-power (see §14.5).

### 14.2 Per-power config
A power may ship its own `config.yaml` in its folder. At `setup`, it reads via
`ctx.config.get("powers.web_shooter.beam_speed", default=...)`. Keys are always
namespaced under the power's `name`.

### 14.3 Precedence (highest wins)
1. CLI flags (when added)
2. `powers.yaml` overrides
3. Per-power `config.yaml`
4. `default.yaml`
5. Code default passed to `get()`

### 14.4 Rules
- **Every tunable is config.** Colors, speeds, cooldowns, thresholds, particle
  counts — all in YAML.
- **No secrets, no absolute paths** in committed YAML. Use `data/` for runtime
  output (gitignored).
- **Validate at startup** (PF9 — see §14.6). If a required key is missing or a
  value is the wrong type, fail fast with a clear, located message rather than
  crashing mid-loop.

### 14.5 Per-power config split (scalability)
At >10 powers, a single `config/powers.yaml` becomes a merge-conflict magnet.
Each power's overrides then live in `powers/<name>/config.yaml` and are merged
automatically; `config/powers.yaml` is reserved for the **enabled list** and
**keybinds/ordering** only. This split is transparent to callers — `get()`
behaves identically regardless of where a key physically lives.

### 14.6 Schema validation (PF9)
All loaded YAML is validated against **Pydantic v2 models** at startup, before
the main loop starts:

```python
# core/config_manager.py
class CameraConfig(BaseModel):
    index: int = 0
    width: int = 1280
    height: int = 720
    fps: int = 30
    mirror: bool = True

class PowersConfig(BaseModel):
    enabled: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=lambda: ["_template"])
    keybinds: dict[str, int] = Field(default_factory=dict)
    fault_threshold: int = 5

class AppConfig(BaseModel):
    camera: CameraConfig = Field(default_factory=CameraConfig)
    powers: PowersConfig = Field(default_factory=PowersConfig)
    debug: bool = False
    # ... grows as features arrive
```

**Why:** turns silent misconfigurations (typo in a key, wrong type, missing
required field) into a precise startup error like
`camera.fps: input 'thirty' is not a valid integer`. Per-power configs use a
relaxed model (`dict[str, Any]`) but each power may declare its own nested
Pydantic model and validate via `ctx.config.power_schema(name, Model)`.
`pydantic` joins Phase-1 deps (see §23).

---

## 15. Error Handling Strategy

### 15.1 Three tiers

| Tier | Example | Response |
|---|---|---|
| **Transient / recoverable** | Dropped frame, camera hiccup | Log warning, retry, continue loop |
| **Configuration / programmer** | Missing config key, bad power class | Fail fast at startup with clear message |
| **Fatal / environmental** | No camera, MediaPipe import fails | Clean shutdown with actionable error |

### 15.2 Rules
- **Never swallow exceptions silently.** `except Exception: pass` is forbidden
  outside a documented retry boundary, and even there it must log.
- The main loop **never crashes on a single bad frame.** `read()` returns
  `None`, the loop reconnects.
- Vision trackers return **Null-Object results** (`detected=False`) instead of
  `None`, so downstream code has no `None`-checks everywhere.
- Use custom exception types in `utils/` only when callers need to distinguish
  them; otherwise let standard exceptions propagate to the Director.

---

## 16. Performance Guidelines

The hot path is the per-frame loop. These rules keep it fast:

1. **No per-frame allocations.** Pre-allocate the overlay, particle pool,
   landmark buffers. Reuse, don't `new`.
2. **`dt`-driven everything.** Framerate-independent motion; also means physics
   stays stable at 30 or 60 fps.
3. **Conditional tracking.** A power with `needs_hands=False, needs_pose=True`
   must not pay for hand tracking. The app honors the flags.
4. **Vectorize with NumPy.** Per-pixel Python loops are forbidden in the hot
   path; use NumPy/boolean masks/OpenCV calls.
5. **Preload assets.** Images and sounds load once at startup.
6. **Profile before optimizing.** `PerformanceMonitor` exposes per-stage times.
   Optimize the stage that's actually slow, not the one that *feels* slow.
7. **Cap particle counts.** A misbehaving power shouldn't drop FPS for everyone.
8. **Resize before heavy work.** Run vision on a downscaled frame if accuracy
   allows; composite effects at full res.

Target: **stable 30 fps** at 1280×720 on a mid-range laptop with one active
power. 60 fps is a stretch goal, not a baseline.

---

## 17. Asset Management

- All binary assets live under `assets/`.
- **One subfolder per power** for its private assets:
  `assets/sounds/web_shooter/*.wav`, `assets/textures/web_shooter/*.png`.
- Shared assets go directly under `assets/sounds/`, `assets/textures/`, etc.
- **Keep assets small.** Compress images; prefer `.png` for RGBA sprites.
- Large files (>1 MB) or model weights: document where to download them in the
  power's README; **do not commit**. Use Git LFS if truly needed.
- `AssetLoader` is the **only** module that knows the on-disk layout.
  Everything else asks `assets.image("web_shooter/beam")`.

---

## 18. Logging Strategy

- One logger configured in `utils/logger.py`; every module does
  `logger = get_logger(__name__)`.
- Levels:
  - `DEBUG` — per-frame detail (behind F1).
  - `INFO` — startup, power switches, recording start/stop.
  - `WARNING` — recoverable issues (dropped frames, missing optional asset).
  - `ERROR` — non-fatal but user-visible failures.
- Logs write to console **and** `data/logs/animevision.log` (rotating).
- **Never log per-frame at INFO** — it floods the file. Per-frame detail is
  DEBUG only.

---

## 19. Testing Strategy

### 19.1 What we test (and how)
- **Pure logic is unit-tested with no camera:** `utils/geometry`, gesture
  thresholds, easing curves, particle physics step.
- **Vision trackers:** tested with saved fixture frames (images on disk) — not
  a live webcam. CI-friendly.
- **Powers' `update` logic:** tested with fake `HandResult`/`PoseResult` and
  assertions on internal state. `draw` is not unit-tested (visual).
- **Effect primitives:** tested with small synthetic overlays where feasible
  (e.g. "beam draw produced non-zero alpha in expected region").

### 19.2 What we do NOT unit-test
- The live camera, the OpenCV window, MediaPipe's internals, audio output.

### 19.3 Rules
- Tests live in `tests/`, mirror source layout.
- **CI must pass with no webcam and no GPU.**
- Use `pytest`. Fixtures in `tests/conftest.py`.
- Aim for high coverage on `utils/` and `gesture_engine` (the highest-value,
  lowest-effort tests). Renderer/powers are best-effort.

### 19.4 Running
```bash
pytest -q
```

---

## 20. Git Workflow & Branching Strategy

### 20.1 Branch model (simple, GitHub-flow style)

```
main           ── always runnable, always green (CI passes)
 │
 ├─ feature/M1-camera-manager
 ├─ feature/web-shooter
 ├─ fix/particle-pool-overflow
 └─ docs/adding-a-power
```

- **`main` is sacred.** Anything merged runs end-to-end. Never commit broken
  code to `main`.
- **One branch per milestone or feature.** Short-lived (days, not weeks).
- **Branch naming:** `feature/<topic>`, `fix/<topic>`, `docs/<topic>`,
  `refactor/<topic>`, `test/<topic>`.

### 20.2 Workflow
1. `git checkout -b feature/<topic>` from latest `main`.
2. Commit in small, reviewable chunks.
3. Push, open a Pull Request.
4. CI must pass. At least one review for non-trivial changes.
5. Squash-merge into `main`.

### 20.3 Rules
- **Commit per logical unit**, not per day. (See §21.)
- **Never force-push to `main`.**
- **Keep PRs focused.** A PR does one thing. "Add Web Shooter" is one PR;
  "Add Web Shooter and also refactor particles" is two.

---

## 21. Commit Message Conventions

Use **Conventional Commits**:

```
<type>(<scope>): <imperative summary>

<optional body — why, not what>

<optional footer>
```

**Types:** `feat`, `fix`, `docs`, `refactor`, `test`, `perf`, `chore`, `build`,
`ci`, `style`.

**Examples:**
```
feat(camera): add CameraManager with reconnect-on-drop
fix(particles): cap pool to avoid unbounded growth
docs(arch): add ARCHITECTURE.md engineering handbook
test(gesture): cover pinch threshold edge cases
perf(renderer): pre-allocate overlay buffer once
```

**Rules:**
- Imperative mood: "add", not "added" or "adds".
- Summary ≤ 72 chars.
- Reference issues in the footer: `Closes #12`.

---

## 22. Contribution Guidelines

### 22.1 Adding a power (the canonical path)
1. Copy `powers/_template/` → `powers/<your_power>/`.
2. Rename the class, set `name`, `display_name`, `needs_hands`, `needs_pose`.
3. Implement `setup`, `update`, `draw`, and the gesture hooks you need.
4. Add assets to `assets/sounds/<your_power>/` and `assets/textures/<your_power>/`.
5. Add a `config.yaml` for tunables.
6. Add your power to `config/powers.yaml`.
7. Write tests for your `update` logic in `tests/test_powers/test_<your_power>.py`.
8. Write a short `README.md` in the power folder with a demo gif.
9. Open a PR.

**You must not edit `core/`, `vision/`, or `renderer/` to add a power.** If you
think you need to, that's a sign the engine is missing a capability — open an
issue first and discuss extending `PowerContext`.

### 22.2 General rules
- Every PR passes CI (lint + tests).
- Every PR updates docs if behavior changes.
- Be kind. Review the code, not the person.

---

## 23. Dependency Policy

### 23.1 Phase 1 (MVP — install on day one)
| Package | Purpose |
|---|---|
| `opencv-python >=4.9` | camera, drawing, window |
| `mediapipe >=0.10` | perception (see §25 risk) |
| `numpy >=1.26` | arrays |
| `pygame >=2.5` | audio |
| `pyyaml >=6.0` | config loading |
| `pydantic >=2.5` | config schema validation (PF9) |
| `pytest` *(dev)* | tests |
| `ruff` *(dev)* | lint + format |

### 23.2 Adding a dependency
- Justify it in the PR: what does it enable, why not pure NumPy/OpenCV?
- Pin a **minimum** version in `requirements.txt`; avoid upper caps unless
  there's a known break.
- Heavy optional deps (torch, onnxruntime, ultralytics, fastapi) live behind a
  power or a feature flag — **never required for the base install.**

### 23.3 Reproducibility
- `requirements.txt` is pinned enough to reproduce a working install on
  Python 3.11.
- `pyproject.toml` carries metadata + dev extras.

---

## 24. Roadmap & Milestones

| # | Milestone | Done when… |
|---|---|---|
| **M0** | Skeleton + tooling | Repo, `pyproject.toml`, venv (Py3.11), CI runs `pytest`, `python main.py` opens the webcam and shows FPS. |
| **M1** | Core engine (no powers) | CameraManager, FramePipeline with `dt`, ConfigManager, AssetLoader, PerformanceMonitor, HUD. Frame mirrored, FPS stable. |
| **M2** | Vision layer | `vision/hands.py` + `vision/pose.py` return dataclasses; landmark→pixel utils + tests pass. |
| **M3** | Gesture engine | 3–4 gestures detected; unit-tested with fake data. |
| **M4** | Renderer + Audio | RGBA overlay compositing; particle pool; sound plays on keypress; basic `animation/` easing. |
| **M5** | Power framework | `BasePower`, `PowerContext`, `registry`, working `_template` power. Number keys switch powers. |
| **M6** | **First real power: Web Shooter** | Gesture → beam + particles + sound. The project "feels alive." |
| **M7** | Kamehameha | Charge-up state machine via `animation/`; two-hand pose; sustained beam. Proves the framework generalizes. |
| **M8** | Magic Drawing | Persistent trail; introduces off-screen paint surface. |
| **M9** | Polish + **Recording** | Power selector UI, `recording/` (F12 → mp4/gif/png), screenshots, README gifs, `adding_a_power.md`. |
| **M10** | Stretch | Pose-only powers (Thunder Breathing, Domain Expansion), optional ONNX/YOLO, `ai/` narration, FastAPI stats. |

**First build order:** Web Shooter → Magic Drawing → Iron Man HUD → Kamehameha
→ Thunder Breathing → Flame/Water Breathing → Shadow Clone → Snap → Domain
Expansion. Each later power reuses primitives from earlier ones.

---

## 25. Risks & Guardrails

1. **Python 3.14 vs MediaPipe wheels.** MediaPipe lags new CPython releases.
   **Target Python 3.11.** Document in README; pin in CI. *(Highest current risk.)*
2. **Magic numbers in powers.** → All tunables in YAML (§14).
3. **Powers drawing on the raw frame.** → Powers draw only to the RGBA overlay
   (§7.5, §9.5). Reviewers reject PRs that violate this.
4. **Per-frame allocations.** → Pre-allocate overlay + particle pool (§16).
5. **MediaPipe types leaking into powers.** → Convert at the `vision/` boundary
   into our dataclasses (§7.3).
6. **Frame-count-based animation.** → Always multiply by `dt` (§3.2, §16).
7. **Blocking audio.** → Preload at startup (§7.7).
8. **God-object `App`.** → Keep `app.py` as a thin Director; push logic down.
9. **Over-engineering the plugin system.** → No manifests, no hot-reload, no
   sandboxing yet (§3.3). Folder + class + registry is enough.
10. **Skipping tests on pure logic.** → Geometry + gesture math must be tested
    (§19).
11. **Committing large assets / venv.** → Strong `.gitignore` from day one.
12. **Cooperative power stacking** (later). When multiple powers run at once,
    z-order, overlay contention, and gesture conflicts need a real design — do
    not bolt it on. Defer to a dedicated milestone.

---

## 26. Glossary

| Term | Meaning |
|---|---|
| **Director** | `app.py` — wires subsystems and runs the loop. |
| **Power** | A plugin that produces one effect (e.g. Web Shooter). |
| **PowerContext** | The small toolbox of services handed to each power. |
| **Overlay** | The RGBA canvas powers draw onto, later composited onto the frame. |
| `dt` | Seconds since the previous frame; the basis of all animation. |
| **Tracker** | A `vision/` module that converts raw frames into landmark dataclasses. |
| **Gesture** | An interpreted intent (`FIST`, `PINCH`) emitted by `GestureEngine`. |
| **Null-Object result** | A tracker result with `detected=False` instead of `None`. |
| **Plugin boundary** | The rule that `core/` never imports a specific power. |
| **Hot path** | The per-frame loop; performance rules apply here. |

---

## 27. Document Changelog

| Version | Date | Change |
|---|---|---|
| v1.0 | 2026-07-05 | Initial handbook. Established layers (core/vision/renderer/animation/audio/recording/powers/ui/utils), subsystem contracts, plugin system, power interface, coding/naming/test/git standards, roadmap, risks. |
| v1.1 | 2026-07-05 | Applied DESIGN_REVIEW Priority Fixes PF1–PF12. LICENSE = MIT (PF1). `HandTracker` returns `list[HandResult]` (PF2). Generic `BaseTracker[R]` (PF3). Added `core/events.py` EventBus (PF4) + `core/app_state.py` FSM (PF5). Plugin fault isolation in §7.8/§9.3/§9.5 (PF6). `ENGINE_API_VERSION` + `BasePower.min_api` API versioning (PF7). `AGENTS.md` added (PF8). Pydantic config schema validation in §14.6 (PF9). `audio/` collapsed into `core/audio.py` (PF11). `tests/fixtures/` + `conftest.py` reserved (PF12). §8 patterns table extended (EventBus/FSM/Command/Fault Isolation). PowerContext documents ISP tech-debt note. **Architecture unchanged** — only approved PF improvements applied. |

---

## 28. DESIGN_REVIEW Priority Fix Cross-Reference

This section proves every Priority Fix from `DESIGN_REVIEW.md` §5 has been
applied to this handbook. **PF13** (render-graph redesign, pre-M4) and **PF14**
(perception-worker-thread, pre-M2) are scheduled design addenda, not edits to
the current architecture — they do not modify this document until their
respective milestones approach.

| Fix | Description | Applied where |
|---|---|---|
| PF1 | LICENSE = MIT | §5 folder structure (LICENSE marker), README rewrite at M9 |
| PF2 | `HandTracker.update() -> list[HandResult]` | §7.3, §7.4, §7.8, §7.11, §10.1 |
| PF3 | Generic `BaseTracker[R]` Protocol | §7.3 |
| PF4 | `core/events.py` EventBus | §5, §4.1, §4.3, §7.11, §7.12, §8, §10.3 |
| PF5 | `core/app_state.py` FSM | §5, §7.11, §7.13, §8 |
| PF6 | Plugin fault isolation | §7.8, §9.3, §9.5, §8 |
| PF7 | `ENGINE_API_VERSION` + `min_api` | §9.3, §10.1 |
| PF8 | `AGENTS.md` | §5, §6 |
| PF9 | Pydantic config schema | §14.6, §23 |
| PF10 | `--demo` flag + `FakeCamera` | IMPLEMENTATION_GUIDE.md M1 (see guide) |
| PF11 | `audio/` → `core/audio.py` | §5, §4.3, §6, §10.3 |
| PF12 | `tests/fixtures/` + FakeCamera test | §5, §6, IMPLEMENTATION_GUIDE.md M1 |
| PF13 | Render-graph redesign | Scheduled design addendum **before M4** — not yet edited in |
| PF14 | Perception worker thread | Scheduled design addendum **before M2** — not yet edited in | |

---

> **Final reminder for any agent or contributor:**
> When you are about to write code, re-read §3 (principles), §9 (plugin rules),
> §10 (power interface), §11 (coding standards), and §15 (error handling).
> When in doubt, choose the option that keeps files small, responsibilities
> singular, and the plugin boundary intact.
