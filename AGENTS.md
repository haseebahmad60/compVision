# AGENTS.md — Instructions for AI Coding Agents

> If you are an AI agent (ZCode, Codex, Claude Code, GLM, Copilot, Gemini CLI,
> Cursor, Continue, etc.) working on this repository, **read this file first**
> and follow it strictly.

---

## 1. Read these documents before writing any code

In this order:

1. **`AGENTS.md`** (this file)
2. **`ARCHITECTURE.md`** — the engineering handbook (the source of truth)
3. **`IMPLEMENTATION_GUIDE.md`** — milestone-by-milestone execution plan
4. **`DESIGN_REVIEW.md`** — Priority Fixes (PF) already applied to the docs

**Conflict priority** (when two documents disagree):

```
DESIGN_REVIEW.md  >  IMPLEMENTATION_GUIDE.md  >  ARCHITECTURE.md
```

---

## 2. The five rules that matter most

1. **MediaPipe is imported ONLY in `animevision/vision/`.** Nothing else may
   `import mediapipe`. Verify with:
   `grep -rn "import mediapipe" animevision/ | grep -v vision/`
2. **Powers draw ONLY to the RGBA overlay**, never to the raw camera frame.
3. **`core/` never imports a specific power by name.** Adding a power must not
   touch `core/`, `vision/`, or `renderer/`.
4. **All tunables live in YAML config** (`config/` or per-power `config.yaml`),
   never as magic numbers in Python.
5. **Animation is `dt`-driven.** Never key animation on frame count.

---

## 3. Workflow per milestone

1. Read the milestone section in `IMPLEMENTATION_GUIDE.md`.
2. Read the relevant subsystem contracts in `ARCHITECTURE.md` §7.
3. Create files in the listed order, **stubbed first** (`pass` + docstring).
4. Verify imports work before implementing.
5. Implement **one file at a time**; verify nothing breaks before the next.
6. Tick every box in the milestone's **Definition of Done**.
7. Commit with Conventional Commits (`ARCHITECTURE.md` §21).

**Never skip ahead.** M0 fully working before M1. M1 before M2. Etc.

---

## 4. Coding standards (summary — see ARCHITECTURE.md §11)

- **Python 3.11** target. `from __future__ import annotations` at module top.
- PEP 8, **line length 100**, enforced by `ruff`.
- **Type-hint all public signatures.** `dataclass` for value objects.
- **Docstrings** on modules and all public classes/functions (Google style).
- **Soft file-size ceiling: 250 lines.** Split if it grows past that.
- No `from x import *`. Imports: stdlib → third-party → local, blank-separated.

---

## 5. Testing

- Tests live in `tests/`, mirroring source layout.
- **CI runs without a webcam and without a GPU.** Vision tests use saved
  fixture frames; the gesture engine is pure logic.
- Run: `pytest -q`
- Lint: `ruff check .`

---

## 6. Do NOT do these things

- ❌ Do not create a "God object" `App`. Keep it a thin Director.
- ❌ Do not add globals or singletons. Use dependency injection.
- ❌ Do not commit the virtualenv, `data/` output, or large binary assets.
- ❌ Do not add heavy deps (torch, onnxruntime, ultralytics, fastapi) without
  justification and a feature flag.
- ❌ Do not silence exceptions (`except: pass`). Log them.
- ❌ Do not skip the Definition of Done checklist.
- ❌ Do not modify `DESIGN_REVIEW.md` when applying fixes — apply them to
  `ARCHITECTURE.md` / `IMPLEMENTATION_GUIDE.md` instead.

---

## 7. Current state

**Milestone:** M0 (Skeleton & Tooling) — complete.
**Next milestone:** M1 (Core Engine — CameraManager, FramePipeline, HUD).

The EventBus (`core/events.py`) and AppStateMachine (`core/app_state.py`) are
real at M0 and wired into `App`. Camera/vision/powers arrive at M1+.
