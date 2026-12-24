# Adding an AnimeVision Power

Powers are runtime-discovered plugins. A new power should require no edits to
`core/`, `vision/`, or `renderer/`.

## 1. Copy the template

Copy `animevision/powers/_template` to a lowercase snake-case folder:

```text
animevision/powers/my_power/
  __init__.py
  power.py
  gestures.py
  config.yaml
  README.md
```

Rename `TemplatePower` and update its registry metadata:

```python
class MyPower(BasePower):
    name = "my_power"
    display_name = "My Power"
    version = "1.0.0"
    min_api = 1
    needs_hands = True
    needs_pose = False
```

## 2. Keep configuration local

Put every visual, timing, physics, and threshold setting in the plugin's
`config.yaml`:

```yaml
effect_color: [255, 160, 40]
effect_radius: 64
duration_s: 0.8
particle_rate: 24.0
```

Read settings through the base helper:

```python
radius = int(self._config("effect_radius", 64))
```

The config manager automatically merges the file under
`powers.my_power`. Adding keys does not require changing the engine schema.

## 3. Implement the lifecycle

- `setup(ctx)` stores the injected `PowerContext`, allocates persistent buffers,
  preloads optional audio, and subscribes to events.
- `update(hands, pose, dt)` advances state and physics using seconds, never frame
  count.
- `draw(overlay_rgba)` writes BGRA pixels only to the supplied overlay.
- `teardown()` unsubscribes, stops power-owned audio, and releases private state.
- `status()` returns small read-only values for presentation.

Use only tracker-neutral `HandResult`, `PoseResult`, and `Landmark` values.
MediaPipe must never be imported by a power.

## 4. Bind gestures

Subscribe through `ctx.events` when transitions matter:

```python
ctx.events.subscribe(GestureStartedEvent, self._on_gesture_started)
ctx.events.subscribe(GestureEndedEvent, self._on_gesture_ended)
```

Always unsubscribe in `teardown()`. For continuous geometry, read the detected
hands or pose passed to `update()`.

## 5. Enable the plugin

Add the registry name and a number-key code to `config/powers.yaml`:

```yaml
enabled:
  - my_power

keybinds:
  53: "my_power"  # ASCII code for key 5
```

Restart AnimeVision. The registry imports `my_power.power`, validates the
engine API version, and the selector lists it automatically.

## 6. Test without a webcam

Create `tests/test_my_power.py` with synthetic tracker dataclasses. Cover state
transitions, cooldowns, teardown, and visible overlay alpha. Persistent powers
should assert that full-resolution buffers are allocated once.

```powershell
pytest -q tests/test_my_power.py
ruff check animevision/powers/my_power tests/test_my_power.py
```

Finish with the full suite and add a short demo GIF to the power README.

## Boundary checklist

- No camera access or MediaPipe imports.
- No drawing onto BGR camera frames.
- No imports from another power folder.
- No unbounded particles, frame lists, or queues.
- No Python tunables that belong in YAML.
- No frame-count-driven animation.
