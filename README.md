# AnimeVision AI

[![CI](https://github.com/haseebahmad60/compVision/actions/workflows/ci.yml/badge.svg)](https://github.com/haseebahmad60/compVision/actions/workflows/ci.yml)

Real-time webcam powers driven by hand and pose tracking. AnimeVision keeps
vision inference off the display thread, renders every power into an RGBA
effects pipeline, and records the finished result as MP4, PNG, or GIF.

![Web Shooter demo](docs/images/web_shooter.gif)

![Kamehameha demo](docs/images/kamehameha.gif)

## Powers

| Key | Power | Interaction |
| --- | --- | --- |
| `1` | Debug Power | Tracking and renderer diagnostics |
| `2` | Spider-Man Web | Point to fire; pull and release an attached web |
| `3` | Kamehameha | Hold palms together to charge, then spread to fire |
| `4` | Magic Drawing | Point to draw; peace sign hovers; fist or open palm clears |
| `5` | Domain Expansion | Hold both arms wide to open the domain |
| `6` | Thunder Breathing | Raise either wrist above its shoulder to charge and strike |

## Install

AnimeVision targets Python 3.11.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

No webcam is required for the deterministic demo camera:

```powershell
python main.py --demo
```

## Controls

| Key | Action |
| --- | --- |
| `1`-`9` | Select an enabled power |
| `P` | Pin or hide the power selector |
| `D` / `F1` | Toggle vision and performance diagnostics |
| `R` / `F12` | Start or stop MP4 recording |
| `S` / `F11` | Save a PNG screenshot |
| `G` | Capture a bounded GIF loop |
| `H` | Open the controls overlay |
| `W` | Fire the active power's keyboard demo |
| `Esc` | Quit and flush active recordings |

Exports are written under `data/recordings`, `data/screenshots`, and
`data/gifs`. Video uses the broadly supported `mp4v` OpenCV codec by default.

## Architecture

The system is split into tracker-neutral vision dataclasses, a pure gesture
engine, plugin-discovered powers, reusable effects, and a preallocated RGBA
compositor. MediaPipe imports are confined to `animevision/vision/`; powers
never draw on raw camera frames or import camera services.

Read [ARCHITECTURE.md](ARCHITECTURE.md) for contracts and performance rules.
To add a power, follow [docs/adding_a_power.md](docs/adding_a_power.md).

## Quality

```powershell
pytest -q
ruff check .
```

CI tests run without a webcam or GPU. The 1280x720 compositor, persistent
drawing surface, capture outputs, and power state machines all have synthetic
coverage.
