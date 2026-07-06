# AnimeVision AI

> Webcam-driven anime/superhero-style computer-vision visual effects. Trigger
> powers like the Spider-Man Web Shooter, Kamehameha, and Magic Drawing using
> hand gestures, pose detection, and motion tracking.

<p align="center"><em>Pre-alpha. Currently at Milestone 0 (project skeleton).</em></p>

---

## Status

| Milestone | Status |
|---|---|
| **M0 — Skeleton & Tooling** | ✅ Complete |
| M1 — Core Engine (camera, frame pipeline, HUD) | ⏳ Next |
| M2 — Vision layer (MediaPipe hands/pose) | Planned |
| … | See `IMPLEMENTATION_GUIDE.md` for the full roadmap |

---

## Quick start

```bash
# 1. Create a Python 3.11 virtual environment (required before M2)
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 2. Install dependencies
pip install -r requirements-dev.txt

# 3. Run
python main.py
```

At M0 this opens an OpenCV window titled **"AnimeVision AI"**. Press **ESC** to
quit. (Camera + FPS overlay arrive at M1.)

---

## Engineering documents

This project is specification-driven. Read these before contributing:

| Document | Purpose |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | The engineering handbook — layers, contracts, coding standards, plugin rules |
| [`IMPLEMENTATION_GUIDE.md`](IMPLEMENTATION_GUIDE.md) | Milestone-by-milestone execution plan (files, signatures, Definition of Done) |
| [`DESIGN_REVIEW.md`](DESIGN_REVIEW.md) | Principal-engineer review of the design + Priority Fixes |
| [`AGENTS.md`](AGENTS.md) | Onboarding for AI coding agents (read first if you are an agent) |

---

## Project layout

```
animevision/        importable Python package
  core/             orchestration & engine (EventBus, AppStateMachine, App)
  utils/            pure helpers + logger
config/             YAML configuration (validated by Pydantic at M1)
tests/              pytest suite (no webcam required)
data/               runtime output (gitignored)
assets/             sounds, textures, HUD graphics
```

See `ARCHITECTURE.md` §5 for the full target structure.

---

## License

[MIT](LICENSE)
