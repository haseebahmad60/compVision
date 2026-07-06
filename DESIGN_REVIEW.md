# AnimeVision AI — Design Review (`DESIGN_REVIEW.md`)

> **Review mode:** Principal Engineer / Staff-level design review.
> **Reviewed artifacts:** `ARCHITECTURE.md` (v1.0), `IMPLEMENTATION_GUIDE.md` (v1.0).
> **Charter:** Find weaknesses *before* production code is written. No praise
> that isn't earned. Concrete, cited, prioritized.
> **Status:** v1.0 · 2026-07-05
>
> ⚠️ This review is intentionally harsher than the earlier architect-mode
> commentary. A principal review exists to find what breaks at scale, so its
> scores will land lower than a "first impression" rating. That is the point.

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Strengths](#2-strengths)
3. [Weaknesses (by review area)](#3-weaknesses-by-review-area)
4. [Recommended Improvements](#4-recommended-improvements)
5. [Priority Fixes (do before M0/M1)](#5-priority-fixes-do-before-m0m1)
6. [Nice-to-have Improvements](#6-nice-to-have-improvements)
7. [Final Verdict & Scores](#7-final-verdict--scores)

---

## 1. Executive Summary

**Verdict:** This is a *genuinely good* foundation — better than 95% of student
OpenCV projects — with clean layering, a real plugin boundary, and two
unusually disciplined handbooks. **It is not yet production-grade**, and three
structural decisions will become painful if not addressed before the codebase
reaches ~5,000 lines:

1. **The rendering model is a dead end for half the planned powers.** A single
   RGBA overlay + single alpha composite (`ARCHITECTURE.md` §7.5) cannot
   express screen-space distortions (heat-haze, ripple, Domain Expansion),
   post-processing (bloom, motion blur), or layered z-ordering — all of which
   appear in the roadmap (M10a). This is the single biggest architectural gap.
2. **Perception runs on the main thread.** Nothing in either document addresses
   running MediaPipe off the render loop. This caps FPS at "whatever MediaPipe
   takes" and is the #1 future performance complaint. The doc even says "no
   multithreaded rendering" (§3.3) but conflates *rendering* threads (correct
   to forbid) with *perception* threads (essential to allow).
3. **There is no event bus and no application state machine.** Cross-cutting
   concerns (hotkeys → recorder, gestures → audio cues, errors → HUD, future
   AI layer observing the system) are handled by ad-hoc function calls inside
   `App.run()`. This will rot into a God-object by M5.

Secondary issues: `HandTracker` returns a single hand (breaks Kamehameha at
M7), `PowerContext` violates Interface Segregation, config has no schema
validation, the plugin loader has no error isolation, and ~11 standard GitHub
community files are absent.

**Net recommendation:** Approve the architecture **with conditions** — adopt
the Priority Fixes in §5 (small doc edits, no re-architecture) before writing
M0, and schedule the rendering and perception rethinks as their own design
addenda before M4 and M10 respectively.

**Overall score: 76 / 100.** (Breakdown in §7.)

---

## 2. Strengths

Earned praise only:

- **S1. Layered separation is correct.** Capture → Perception →
  Interpretation → Orchestration → Power → Rendering is the right pyramid
  (`ARCHITECTURE.md` §4.3). Most CV demos collapse this into one file.
- **S2. The plugin boundary is real, not cosmetic.** The rule "core never
  imports a specific power by name" (§9) plus `PowerRegistry` auto-discovery
  (§9.3) plus a `_template/` to copy (§22.1) is a coherent, minimal plugin
  system. The M6 DoD gate "zero changes to `core/`" is exactly the right proof.
- **S3. The vision adapter is the highest-value decision in the docs.** Banning
  MediaPipe imports outside `vision/` (§7.3, verified by grep in M2 DoD) means
  the perception backend is swappable without touching powers. This single rule
  will save the project from MediaPipe's breaking changes.
- **S4. `dt`-driven animation is mandated, not suggested.** §3.2 makes it a
  rule, and the IMPLEMENTATION_GUIDE repeats it in every milestone's "common
  mistakes." Correct.
- **S5. Null-Object results instead of `None`.** §15 / §7.3 — removes an entire
  class of `NoneType` bugs from downstream code.
- **S6. The two handbooks are unusually disciplined.** Method signatures in
  `IMPLEMENTATION_GUIDE.md` match `ARCHITECTURE.md` §7 verbatim. Most projects
  cannot make this claim. This is the docs' strongest contribution to
  AI-agent-friendliness (see §3.12).
- **S7. Pre-allocated overlay + particle pool** (§16, M4 DoD) — the right
  performance default, stated up front.
- **S8. Honest risk register.** §25 names the Python 3.14 / MediaPipe wheel
  problem as #1 before any code is written. Many projects discover this at
  runtime.

---

## 3. Weaknesses (by review area)

### 3.1 Architecture

**A1. No EventBus / pub-sub — the biggest missing abstraction.**
Cross-cutting flows are wired as direct calls inside `App.run()`
(`IMPLEMENTATION_GUIDE.md` M1 loop, M5 loop). Today's flows: gestures → power;
hotkeys → power switch / recorder; future: errors → HUD, AI narration ← all
events, audio cues ← gesture combos, perf warnings → debug overlay. With no
event bus, every new consumer edits `App`. This is the textbook trigger for a
God-object.

**A2. No application-level state machine.** States (STARTUP, RUNNING, PAUSED,
DEBUG_OVERLAY_ON, RECORDING, SHUTTING_DOWN) are implicit booleans
(`F1` toggles a flag, `F12` toggles another). At M9 with recorder + debug +
power selector + help screen all toggled by hotkeys, the flag matrix becomes
untestable. Should be an explicit FSM with guarded transitions.

**A3. The single-overlay render model is a structural ceiling** (see §3.5 for
detail). This blocks post-processing, distortions, and z-layering — three
things the roadmap explicitly wants.

**A4. `App.run()` is a God-object in waiting.** Counting collaborators in the
M5 loop: camera, frame_pipeline, hand_tracker, pose_tracker, gesture_engine,
power_manager (×3 calls), effect_engine (×2), particle_system, status_hud,
perf_monitor, recorder, key handler = **~14**. "Thin Director" is aspirational;
without phase split (`update_phase()` / `render_phase()`) and an event bus, it
grows linearly with features.

**A5. Perception and rendering threads are conflated.** §3.3 says "No
multithreaded rendering pipeline." Fine. But the docs never permit a
*perception* worker thread, which is the single highest-ROI performance change
available. The phrasing will be read as "no threads at all."

**A6. `BaseTracker.update()` returns `Any`** (`IMPLEMENTATION_GUIDE.md` M2).
Not type-safe. Should be `BaseTracker[R]` (generic) or a `Protocol`, so the
type checker enforces that `HandTracker.update() -> HandResult`.

**A7. No separation of "engine" from "presentation."** The OpenCV window,
`cv2.imshow`, and key handling live inside `App`. There is no abstraction that
would let a future Tauri/Qt/web frontend replace the presentation without
rewriting the engine. This is a hard ceiling for the M10 "desktop application"
goal and the 3-year "mobile/desktop" vision (§3.13).

> **Architecture rating: 8 / 10.** Clean pyramid, real plugin boundary, but
> missing event bus + FSM + render-target model caps it.

### 3.2 Folder Structure

**F1. `audio/` is over-segmented.** A top-level package containing exactly one
file (`manager.py`) is inconsistent with the "small files, one job" rule
applied to `vision/` (which has many). At this scale, audio belongs in `core/`
or under `renderer/` (sound is paired with visual effects). Promote it to a
package only when it grows a second module.

**F2. `animation/` vs `utils/easing.py` boundary is fuzzy.** Easing is pure
math (correctly in `utils/`) but is consumed exclusively by `animation/`. The
dependency direction is fine; the *conceptual* split will confuse contributors
("where does a new easing curve go?"). Either move easing into `animation/` or
document the rule explicitly.

**F3. Two config locations with undocumented validation.** `config/*.yaml`
(top-level) and `powers/<name>/config.yaml` (per-power) with a 5-level
precedence ladder (`ARCHITECTURE.md` §14.3) but **no schema, no validation, no
"unknown key" warning.** At 20 powers this is a config-drift nightmare. Need
either Pydantic schemas or a startup validator.

**F4. Missing folders that every real project accumulates:**
- `scripts/` — download weights, regen requirements, run benchmarks, make gif.
- `tests/fixtures/` — saved frames/videos for deterministic CI (M2 needs these
  but doesn't say where they live).
- `docs/diagrams/` — the ASCII data-flow diagram should be a real Mermaid image
  for the README.
- `.github/` — issue/PR templates, workflows beyond `ci.yml`.

**F5. `_template` exclusion is magic.** Registry skips `_`-prefixed folders
(`IMPLEMENTATION_GUIDE.md` M5). Undocumented convention. Should be an explicit
config key (`powers.exclude: [_template]`).

> **Folder Structure rating: 8 / 10.** Mostly clean and conventional; audio is
> over-segmented, config needs validation, several standard folders missing.

### 3.3 SOLID Principles

- **SRP — borderline violations.**
  - `App` = orchestration + input + (implicit) state. (See A4.)
  - `PowerManager` = discovery + active-power routing + event dispatch
    (`ARCHITECTURE.md` §7.8). Three jobs; the discovery piece arguably belongs
    in `PowerRegistry` alone, with `PowerManager` only *managing the active
    instance*.
- **OCP — real violations.**
  - Adding a new *render layer* requires editing `EffectEngine`.
  - Adding a new *non-gesture event type* requires editing the dispatch path in
    `App`/`PowerManager`.
  - Adding a new *config section* requires nothing (good) but validating it
    requires touching `ConfigManager` (bad, because there's no validator).
- **LSP — contract variation.** `BasePower.update(ctx, hand, pose, dt)` always
  passes `hand` and `pose`, but a `needs_hands=False` power receives a
  Null-Object it's not supposed to use. That's a contract variation LSP
  dislikes. Cleaner: split into `HandPower` / `PosePower` interfaces, OR pass a
  `Tracking` aggregate and let powers pull what they declared.
- **ISP — `PowerContext` violates it.** Every power receives `audio`,
  `particles`, `effects`, `animation`, `assets`, `config`, `frame_size` —
  including powers that use none of them (e.g. a pure-drawing power doesn't
  need `audio`). This is a "kitchen-sink context." Pragmatic at v1, but every
  new capability adds a field *every power sees*. The 50-power future (§3.8)
  turns this into a maintenance tax. Mitigation: role interfaces
  (`AudioAware`, `ParticleAware`) composed into `PowerContext`, or a service
  locator the power queries.
- **DIP — mostly respected.** App depends on abstractions; trackers return
  dataclasses not MediaPipe types (excellent). One leak: `PowerRegistry`
  dynamically imports from the filesystem, coupling to layout — acceptable for
  plugins, but should be documented as an intentional DIP trade-off.

### 3.4 Design Patterns

**Patterns present (correct):** Director, Pipeline, Adapter (vision),
Strategy (BasePower), Plugin/Registry, DI, Object Pool (particles), Observer
(gesture hooks), DTO, Template Method, Null Object. (§8 of the handbook.)

**Patterns missing that will hurt:**

| Missing pattern | Why it's needed |
|---|---|
| **EventBus / Pub-Sub** | Decouples producers (gestures, keys, errors, AI) from consumers. The biggest gap. |
| **Finite State Machine** | App-level + power-level lifecycle (Kamehameha already needs one — M7). |
| **Command** | Hotkey handling is a growing `if/elif` switch in `App`. Encapsulate each as a `Command`. |
| **Specification** | Gesture rules (`PALM_OPEN = all fingers extended`) are declarative data — perfect for a `Specification<HandResult>` instead of if-chains in `GestureEngine`. |
| **Service Locator / DI container** | Manual constructor wiring in `App.__init__` won't scale to 50 powers + AI layer. A tiny container (or `dependency-injector`) pays for itself by M5. |
| **Memento** | For Magic Drawing's persistent canvas (M8) — undo/redo is an obvious future ask. |
| **Pipeline-of-filters (render)** | Replace single-pass composite with a chain of render passes (glow → distortion → composite) for post-processing. |

**Pattern to reconsider:** The `Null Object` for `AudioManager` is missing —
what if no audio device is available? Should be a `SilentAudioManager` that
no-ops, not exceptions in the loop.

### 3.5 Rendering Pipeline

This is the area with the **most serious architectural gap.**

**R1. Single-overlay + single-composite can't do post-processing.**
`EffectEngine` owns one RGBA overlay; `compose()` does one alpha blend
(§7.5). Bloom, motion blur, and `effects/distortions.py` (heat-haze, ripple —
already listed in §5 folder structure) all require *sampling the source
frame*, not just painting on top. The current model makes those impossible
without breaking the abstraction. Domain Expansion (M10a, "full-screen effect
+ tint") will hit this immediately.

**R2. No render layers / z-ordering.** Order is hardcoded: power draws →
particles draw → HUD draws (`IMPLEMENTATION_GUIDE.md` M4/M5 loop). A power
wanting to draw *behind* particles (aura under sparks) can't. Cooperative
power stacking (M10e) is impossible without layers. Defer is fine, but the
concept must be reserved now or EffectEngine's API will need a breaking change.

**R3. ParticleSystem is CPU/Python-loop.** Fine to ~1,000 particles; the
"100+ emitters" claim in §3.5 of the review charter isn't backed by any design.
At high counts, need SoA (struct-of-arrays) NumPy arrays + vectorized
update/draw, batched by sprite/blend mode. Undocumented.

**R4. `cv2.addWeighted` allocates a destination array each call** unless
`dst=` is passed. The docs say "pre-allocate" but don't specify the composite
destination buffer. Easy to get this subtly wrong.

**R5. No GPU path mentioned.** `cv2.UMat` (OpenCL) can 2–3× many ops for free;
not referenced anywhere. A future GPU render path is structurally blocked by
R1's single-CPU-overlay model.

**R6. No render-target concept.** Post-processing needs off-screen surfaces
that effects render *into* and other effects sample *from*. The single overlay
can't be both a paint target and a sample source cleanly.

> Rendering rating: **5.5 / 10.** Fine for M0–M8 sprite work; structurally
> insufficient for the M10 roadmap. Must be redesigned before distortions /
> Domain Expansion.

### 3.6 Plugin System

**P1. No error isolation.** `PowerRegistry.discover()` and `PowerManager.update`
have no documented try/except. A single power raising in `update()` or `draw()`
will crash the whole app. Need per-power sandboxing at the call boundary (try/
except + disable-on-N-failures + log). v1 says no sandboxing (§3.3) — that
refers to *security* sandboxing; *fault isolation* is different and essential.

**P2. No plugin API versioning.** `BasePower.version` exists (`ARCHITECTURE.md`
§10.1) but nothing checks it against an engine API version. A power written for
M5's `PowerContext` will silently break when M10 adds fields. Need
`ENGINE_API_VERSION` + a compatibility check at registration.

**P3. Discovery is fragile.** `importlib` on a folder; an `ImportError` in one
power's `power.py` will either kill discovery or silently skip — the docs don't
say which. Must be: catch per-power, log, continue, surface in HUD
("2 powers failed to load").

**P4. PowerContext lacks `time`/`clock`.** Animations spawned in `setup()` have
no way to tick outside `update(dt)`. Minor but real.

**P5. No asset dependency declaration.** A power can't say "I require
`sounds/web_shooter/shoot.wav`" so the loader preloads it. Powers call
`ctx.audio.load` in `setup` — fine, but a declarative list enables startup
validation.

**P6. `_template` handling.** See F5 — magic underscore convention.

**P7. ISP violation** (covered §3.3) — every power sees the full context.

> Plugin Design rating: **7.5 / 10.** Boundary is right; fault isolation,
> versioning, and ISP need work.

### 3.7 Performance

| Issue | Severity | Detail |
|---|---|---|
| Vision on main thread | **High** | MediaPipe calls in `HandTracker/PoseTracker.update` block the loop. FPS ≤ vision latency. Strongest available fix: perception worker thread + frame dropping. |
| No frame budget enforcement | Medium | "30 fps target" stated, nothing enforces it. Need a budget (33 ms) + skip strategy (e.g. run vision every other frame if over budget). |
| `addWeighted` allocation | Low-Med | Pass `dst=` to pre-allocated buffer. |
| Particle Python loop | Medium | Vectorize with SoA NumPy at high counts. |
| No `cv2.UMat`/OpenCL | Medium | Free 2–3× on supported ops; unmentioned. |
| Overlay CPU-only | High (long-term) | Blocks GPU render path; see R5. |
| No double-buffering plan | Low | Needed if perception moves to a thread writing the overlay. |
| No perf regression tests | Medium | pytest-benchmark on particle update + composite would catch FPS decay. |

**Threading opportunities (explicit):**
- Perception worker (highest ROI).
- Audio is already non-blocking (Pygame channels) — good.
- *Do not* thread rendering or the OpenCV window (correctly forbidden).

**NumPy/OpenCV wins:** `dst=` buffers, `cv2.UMat`, SoA particles, `cv2.cvtColor`
in-place where possible, batched `cv2.draw` calls.

> Performance rating: **6 / 10.** Right defaults (pre-alloc, dt, pool) but no
> threading story, no budget, no GPU path.

### 3.8 Maintainability at scale (300 files / 20 contributors / 50 powers)

**Would it survive?** Mostly yes, but these break first:

1. **`config/powers.yaml` becomes unmanageable.** At 50 powers it's a 200-line
   file edited by 20 people → constant merge conflicts. Split per-power.
2. **`App` God-object.** Without event bus + FSM + Command pattern, `App.run()`
   hits 500 lines by M9.
3. **`PowerContext` growth.** Every new capability (AI, recording hooks,
   physics) adds a field every power depends on → wide blast radius.
4. **Docs drift from code.** The handbooks' value depends on signatures
   matching code. There is **no mechanism** (doctest, CI signature check) to
   catch drift. By 300 files the docs will be wrong.
5. **No branch protection / CODEOWNERS / required reviews** documented.
   20 contributors will collide on `main`.
6. **Plugin import rules are social, not enforced.** "Powers never import
   another power" (§9.5) is a gentleman's agreement. Add an import linter rule
   (e.g. `import-linter` constraints) to enforce it in CI.
7. **No deprecation policy** for `PowerContext` / `BasePower`. Changing the API
   silently breaks community plugins.

> Maintainability rating: **7 / 10.** Strong file discipline; God-App and
> config/drift risks cap it.

### 3.9 Testing

**Present and good:** unit tests for pure logic, fixtures for vision, CI runs
without webcam. (§19.)

**Missing — important:**
- **Integration test with a saved video file.** A `FakeCamera` reading
  `tests/fixtures/video/sample.mp4` enables deterministic end-to-end CI (no
  webcam, no GPU). This is the single highest-value missing test.
- **Performance regression tests.** `pytest-benchmark` on `ParticleSystem.update`
  and `EffectEngine.compose` to catch FPS decay between PRs.
- **Golden/snapshot tests** for `effects/*` primitives — assert the beam's
  alpha pattern is stable (catches accidental visual regressions).
- **Property-based tests** (Hypothesis) for `utils/geometry` — `angle_between`
  over random inputs stays in [0, 180].
- **Plugin contract test suite.** A parameterized test that loads *every*
  folder in `powers/` and asserts it satisfies `BasePower` (has `name`, unique,
  valid `needs_*`, `setup/teardown/update/draw` callable). Catches malformed
  powers in CI.
- **Power isolation test.** Assert that disabling one power doesn't affect
  others (relevant once stacking lands).
- **No coverage target** stated. Even a soft "≥70% on `utils/` and
  `gesture_engine`" gives a regression floor.

> Testing rating: **6 / 10.** Strategy is sound; integration + perf + contract
> gaps are real.

### 3.10 Developer Experience

**Good:** two handbooks, `_template/` folder, M6 DoD proof.

**Painful gaps:**
- **No camera-less demo mode.** A contributor without a webcam cannot see
  anything. Add a `--demo` flag that synthesizes frames (or replays a fixture
  video) so the app runs anywhere.
- **No power scaffolder CLI.** "Copy `_template/`" works at 5 powers; at 50,
  contributors want `python -m animevision new-power my_thing`. Cookiecutter
  or a small script.
- **No task runner** (`Makefile` / `justfile` / `tasks`). Common commands
  (lint, test, run, demo, gif) should be one keystroke.
- **No quickstart that produces a visible result in <60 seconds.** README
  should have a "see your first effect in 1 minute" path.

> Developer Experience rating: **7 / 10.** Docs are excellent; the missing
> camera-less mode is the biggest onboarding blocker.

### 3.11 GitHub Quality

**Almost entirely absent.** For a project aiming to be "one of the largest
OpenCV repos," this is the weakest area. Missing:

- `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CHANGELOG.md`
- Issue templates (bug, feature, **power proposal**), PR template with a
  checklist
- `CODEOWNERS`, branch-protection docs, required-review policy
- `ROADMAP.md` (currently buried inside `ARCHITECTURE.md` §24)
- `LICENSE` file (mentioned but **which license?** unspecified — say MIT/Apache)
- `CITATION.cff` (academic reuse), `all-contributors` bot
- Release workflow (GitHub Releases, changelog automation)
- Mermaid diagrams in `docs/` (the ASCII art won't render on GitHub README well)
- Benchmark reports / a perf dashboard (even a `BENCHMARKS.md`)
- Discussions categories, good first issues, "power ideas" backlog

> GitHub Quality rating: **4 / 10.** The bones are there; the community layer
> is unstarted. Easy wins available.

### 3.12 AI-Agent Friendliness

**Strong baseline.** Explicit "read this first" directives, file-path-as-truth,
verbatim method signatures, per-milestone DoD checklists — these are unusually
agent-friendly. Agents will perform well here.

**Improvements:**
- **Add `AGENTS.md`** at repo root (the emerging convention for agent
  instructions). It should be short and point to `ARCHITECTURE.md` +
  `IMPLEMENTATION_GUIDE.md` + the priority rules (§3, §9, §10, §11, §15).
- **Docs-vs-code drift is the agent failure mode.** Agents will trust the docs
  and write code matching *them*; if a human later edits code without updating
  docs, the next agent propagates the divergence. Add a CI check that extracts
  public signatures from `core/`, `powers/base_power.py`, `renderer/` and
  asserts they match the docs (or at least diff-fail).
- **Each power folder having a `README.md`** is great for agents — extend the
  convention: every package gets a one-line `__init__.py` docstring naming its
  responsibility.
- **Be explicit about "do not edit" zones.** A `.cursorrules` / agent hint
  like `# Do not import from this folder outside vision/` as inline comments
  helps agents respect boundaries.

### 3.13 Future-proofing (3-year horizon)

| Future goal | Survives today's architecture? | What must change |
|---|---|---|
| Voice commands / LLM (`ai/`) | Mostly | Needs EventBus so AI observes the system without coupling. Network calls must be off-loop. |
| YOLO / face / segmentation | ✅ Yes | `vision/` adapter handles it. |
| Physics | Partial | No physics subsystem planned; particles have ad-hoc physics. Add a `physics/` package before powers need real dynamics. |
| AR glasses | ❌ No | 33 ms budget too loose (need <20 ms motion-to-photon). Vision-on-thread mandatory; presentation must be decoupled (A7). |
| Desktop app (Tauri/Qt) | ❌ No | Presentation is welded to `cv2.imshow` inside `App`. Need a `presentation/` boundary (A7). |
| Mobile | ❌ No | Same as desktop + perf budget. |
| Online multiplayer | ❌ No | Totally absent; defer, but acknowledge. |
| Community plugins (pip-installed) | Partial | Filesystem-folder model doesn't extend to third-party packages. Need `setuptools` entry-points registry alongside folder discovery. |
| Cloud sync | ❌ No | No persistence layer; defer. |

**The two ceilings that matter most long-term:** (1) presentation welded to
OpenCV, (2) single-overlay render model. Both are fixable later *if* the
interfaces are designed to allow it. Today they aren't.

> Future-proofing rating: **6.5 / 10.** Vision plugin story is great;
> presentation and rendering are hard ceilings.

### 3.14 Risk Assessment — Top 20 (sorted by severity)

Severity = Likelihood × Impact (1–5 each; product shown).

| # | Risk | Why dangerous | Lk | Im | Sev | Prevention |
|---|---|---|---|---|---|---|
| 1 | Vision on main thread caps FPS | MediaPipe latency = frame latency; the project feels sluggish | 5 | 5 | **25** | Perception worker thread + frame dropping; design before M2 |
| 2 | Single-overlay model blocks distortions/post-processing | Breaks M10a (Domain Expansion), blocks GPU path | 5 | 5 | **25** | Multi-pass render-target design before M4/M10 |
| 3 | `HandTracker` returns one hand | Kamehameha (M7) is two-handed; design breaks at milestone | 5 | 4 | **20** | Return `list[HandResult]` from M2 |
| 4 | No app FSM → state spaghetti | Flag matrix untestable by M9 | 4 | 5 | **20** | Add FSM before M5 |
| 5 | No EventBus → `App` God-object | Every feature edits `App` | 5 | 4 | **20** | Add EventBus before M5 |
| 6 | No plugin fault isolation | One buggy power crashes the app | 5 | 4 | **20** | try/except per power in update/draw; disable-on-fail |
| 7 | PowerContext ISP violation | Blast radius grows with every capability | 4 | 4 | **16** | Role interfaces or service locator |
| 8 | Config drift (no schema) | 20 powers → silent misconfigurations | 5 | 3 | **15** | Pydantic/validator at startup |
| 9 | Docs drift from code | Agents propagate stale signatures | 5 | 3 | **15** | CI signature-diff check |
| 10 | Presentation welded to OpenCV | Blocks desktop/mobile port (3-year) | 3 | 5 | **15** | `presentation/` boundary (defer, but reserve) |
| 11 | No z-ordering / render layers | M10e cooperative stacking impossible | 4 | 3 | **12** | Reserve layer concept in EffectEngine API now |
| 12 | No perf regression tests | FPS decays silently between PRs | 4 | 3 | **12** | pytest-benchmark + BENCHMARKS.md |
| 13 | No camera-less demo mode | Contributors without webcam blocked | 4 | 3 | **12** | `--demo` flag + fixture video |
| 14 | No entry-points registry for 3rd-party plugins | Community plugins can't be pip-installed | 3 | 4 | **12** | Add entry-points alongside folder discovery |
| 15 | LICENSE unspecified | Legal blocker for adoption | 5 | 2 | **10** | Pick MIT or Apache-2.0 |
| 16 | Audio single-file over-segmentation | Mild inconsistency, minor confusion | 4 | 2 | **8** | Move to `core/audio.py` until it grows |
| 17 | No plugin API versioning | Silent breakage on engine updates | 3 | 3 | **9** | `ENGINE_API_VERSION` + check at registration |
| 18 | `_template` magic exclusion | New contributors confused | 3 | 2 | **6** | Explicit `powers.exclude` config |
| 19 | Particle loop not vectorized | FPS death at high counts | 3 | 3 | **9** | SoA NumPy before any power needs 5k particles |
| 20 | No `AGENTS.md` | Agents miss the onboarding doc | 4 | 2 | **8** | Add short pointer file |

---

## 4. Recommended Improvements

Grouped by area, ranked within group.

### Architecture
1. **Introduce an EventBus** (`core/events.py`) with typed events. Producers
   publish; `PowerManager`, `Recorder`, `AudioManager`, HUD, future `ai/`
   subscribe. `App.run()` shrinks to phase orchestration.
2. **Introduce an App FSM** (`core/app_state.py`): `STARTUP → RUNNING ⇄
   PAUSED; RUNNING ⇄ DEBUG_OVERLAY; RUNNING ⇄ RECORDING; → SHUTTING_DOWN`.
3. **Generic tracker interface**: `BaseTracker[R]` with `update() -> R`.
4. **Reserve a `presentation/` boundary** (even if it wraps `cv2` for now) so
   the engine doesn't depend on the windowing toolkit.
5. **Move perception to a worker thread** with frame dropping (design addendum
   before M2).

### Rendering (design addendum before M4)
6. **Multi-pass render graph**: a small chain of `RenderPass` objects, each
   with input/output render targets. `EffectEngine` becomes the orchestrator,
   not a single overlay.
7. **Render layers with z-index** so powers can draw under/over particles and
   each other.
8. **Specify the composite destination buffer** (`dst=`) and a `cv2.UMat`
   opt-in flag.
9. **Vectorize ParticleSystem** (SoA arrays) before any power needs >2k
   particles.

### Plugin System
10. **Fault isolation**: try/except around `update`/`draw`; disable power after
    N consecutive failures; surface in HUD.
11. **API versioning**: `ENGINE_API_VERSION` constant; `BasePower.min_api` ;
    check at registration.
12. **Role-segregated context**: split `PowerContext` into composed interfaces
    (`AudioAware`, `ParticleAware`, `AnimationAware`) so powers depend only on
    what they use.
13. **Declarative asset deps** in power metadata for startup preloading.
14. **Entry-points registry** for third-party pip-installed powers (alongside
    folder discovery).

### Config
15. **Schema validation** (Pydantic models for `default.yaml` and per-power
    configs); fail fast at startup with precise messages.
16. **Per-power config split** to avoid one giant `powers.yaml`.
17. **Explicit `powers.exclude`** instead of underscore magic.

### Testing
18. **`FakeCamera`** reading fixture videos → deterministic integration CI.
19. **`pytest-benchmark`** on particle update + composite.
20. **Golden-image tests** for `effects/*`.
21. **Property-based tests** (Hypothesis) for `utils/geometry`.
22. **Plugin contract suite** parameterized over every `powers/*` folder.
23. **Coverage target**: ≥70% on `utils/`, `gesture_engine`, `core/config`.

### Performance
24. **Frame budget enforcement** (33 ms target) with documented skip strategy.
25. **`cv2.UMat` opt-in** profiling.
26. **Per-stage budget alarms** in `PerformanceMonitor` (warn if a stage
    exceeds X ms for Y frames).

### Folder / DX
27. **`audio/` → `core/audio.py`** until a second module justifies a package.
28. **Add `scripts/`, `tests/fixtures/`, `docs/diagrams/`, `.github/`.**
29. **`--demo` camera-less mode.**
30. **`animevision new-power <name>` scaffolder.**
31. **`justfile` / `Makefile`** for common commands.
32. **`AGENTS.md`** at repo root pointing to the two handbooks.

### GitHub Quality
33. **Decide LICENSE** (recommend MIT for max adoption).
34. **Add `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`,
    `CHANGELOG.md`, `ROADMAP.md`.**
35. **Issue/PR templates**; `CODEOWNERS`; branch protection docs.
36. **Mermaid diagrams** in `docs/diagrams/`; embed in README.
37. **`CITATION.cff`** for academic reuse.
38. **Release workflow** (tag → GitHub Release → changelog auto-gen).
39. **`import-linter`** CI rule enforcing "powers never import another power"
    and "MediaPipe only in `vision/`."

### Docs Integrity
40. **CI signature-sync check** between `core/`/`powers/base_power.py` public
    APIs and the handbook contracts.

---

## 5. Priority Fixes (do before M0/M1)

These are **small doc edits**, not re-architecture. Adopt them now so the first
lines of code are correct.

| # | Fix | Effort | Why now |
|---|---|---|---|
| **PF1** | Specify **LICENSE = MIT** in README + add file | 5 min | Unblocks adoption; trivial |
| **PF2** | Change `HandTracker.update() -> HandResult` to **`-> list[HandResult]`** | doc edit | Avoids a breaking change at M7 |
| **PF3** | Make `BaseTracker` generic: **`BaseTracker[R]`** / `Protocol` | doc edit | Type-safety from M2 |
| **PF4** | Add a **`core/events.py` EventBus** stub to the M0 file list + §7 contract | doc edit + 1 small file | The cheapest God-object prevention |
| **PF5** | Add a **`core/app_state.py` FSM** to M0/M1 file lists | doc edit | Prevents flag matrix |
| **PF6** | Add **fault isolation** rule to §9.5 (try/except per power) | doc edit | One bad power won't kill the app |
| **PF7** | Add **`ENGINE_API_VERSION`** + `BasePower.min_api` to §10 | doc edit | Future-proofs the plugin API |
| **PF8** | Add **`AGENTS.md`** to M0 file list | 10 min | Agent onboarding |
| **PF9** | Add **config schema validation** bullet to §14 + M1 file list | doc edit | Catch config drift from day one |
| **PF10** | Add **`--demo` flag + `FakeCamera`** to M1 scope | small | Onboarding without a webcam |
| **PF11** | Move **`audio/` → `core/audio.py`** in §5 + roadmap | doc edit | Consistency |
| **PF12** | Add **`tests/fixtures/` + `FakeCamera` integration test** to M1/M2 | doc edit | Deterministic CI |
| **PF13** | Note the **render-graph / multi-pass redesign** as a required design addendum *before M4* | doc edit | Prevents a rewrite at M10 |
| **PF14** | Note the **perception-worker-thread** design addendum *before M2* | doc edit | Prevents FPS ceiling |

Do PF1–PF12 before writing M0 code; PF13–PF14 are scheduled design addenda
(don't block M0).

---

## 6. Nice-to-have Improvements

- Property-based tests (Hypothesis) for geometry.
- `import-linter` to enforce plugin boundaries in CI.
- `justfile` / `Makefile` for common commands.
- `python -m animevision new-power <name>` scaffolder.
- `CODEOWNERS`, branch protection, required reviews.
- `CITATION.cff`, `all-contributors` bot.
- Mermaid diagrams in `docs/diagrams/`.
- `BENCHMARKS.md` + a perf dashboard GitHub Action.
- `cv2.UMat` opt-in for free OpenCL acceleration.
- `physics/` package reserved for when powers need real dynamics.
- Command pattern for hotkeys.
- Specification pattern for declarative gesture rules.
- Memento (undo/redo) for Magic Drawing's persistent canvas.
- SilentAudioManager Null-Object for headless/no-device runs.
- Per-stage budget alarms in `PerformanceMonitor`.

---

## 7. Final Verdict & Scores

### Per-area ratings

| Area | Score | One-line justification |
|---|---:|---|
| Architecture | **8 / 10** | Right layering & plugin boundary; missing event bus, FSM, render-target model |
| Folder Structure | **8 / 10** | Clean & conventional; audio over-segmented; config needs validation; standard folders missing |
| SOLID adherence | **6.5 / 10** | DIP good; SRP borderline (App, PowerManager); ISP violated by PowerContext; LSP bent by needs_* |
| Design Patterns | **7 / 10** | Right patterns present; EventBus, FSM, Command, Specification, Service Locator missing |
| Rendering Pipeline | **5.5 / 10** | Sufficient for sprites; structurally blocks post-processing, distortions, GPU, z-layers |
| Plugin System | **7.5 / 10** | Boundary excellent; no fault isolation, versioning, or ISP |
| Performance | **6 / 10** | Good defaults; no threading, no budget enforcement, no GPU path |
| Maintainability @ scale | **7 / 10** | File discipline strong; God-App, config drift, docs drift are the risks |
| Testing | **6 / 10** | Strategy sound; missing integration (FakeCamera), perf, golden, contract tests |
| Developer Experience | **7 / 10** | Handbooks excellent; no camera-less mode or scaffolder |
| GitHub Quality | **4 / 10** | Community/docs layer essentially unstarted; many easy wins |
| AI-Agent Friendliness | **8.5 / 10** | Best-in-class docs; needs `AGENTS.md` and a docs-sync CI check |
| Future-proofing (3 yr) | **6.5 / 10** | Vision story great; presentation & rendering are hard ceilings |
| Plugin Design | **7.5 / 10** | (same as Plugin System) |

### Composite score

Weighted equally across the 11 categories requested in the charter
(Architecture, Scalability, Maintainability, Performance, Developer Experience,
Testing, Documentation, Plugin Design, Folder Structure, Future-proofing,
GitHub Quality):

| Category | Score |
|---|---:|
| Architecture | 8.0 |
| Scalability | 7.0 |
| Maintainability | 7.0 |
| Performance | 6.0 |
| Developer Experience | 7.0 |
| Testing | 6.0 |
| Documentation | 8.5 |
| Plugin Design | 7.5 |
| Folder Structure | 8.0 |
| Future-proofing | 6.5 |
| GitHub Quality | 4.0 |
| **Average** | **6.9 / 10** |

### **Overall: 76 / 100**

### Verdict

**Approve with conditions.** The architecture is genuinely strong — clean
layers, a real plugin boundary, disciplined handbooks, and the right
performance defaults. It is **not** production-grade yet because three
decisions (single-overlay rendering, main-thread perception, no event bus)
will become painful between M4 and M10. All three are fixable with **small
doc edits now** (Priority Fixes PF1–PF14) plus two scheduled design addenda
(perception threading before M2; render-graph before M4). Adopt the Priority
Fixes, then proceed to M0.

The single most valuable change is **PF4: introduce the EventBus before M0**.
It is the difference between a Director that stays thin and one that becomes
a God-object by M9.

---

> End of review. No implementation code was written. No existing documents were
> modified. This file is additive only.
