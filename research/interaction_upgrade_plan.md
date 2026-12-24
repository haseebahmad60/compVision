# Research & Implementation Plan: Cinematic Interaction Upgrade

This document outlines the research, architectural design, and implementation steps to enhance AnimeVision's interactive features with smoother tracking, clean face mesh overlays, and a new cinematic Air Drawing power, while strictly avoiding meme elements.

---

## 1. Useful Ideas to Borrow

*   **Virtual Painter/Air-Writing (OpenCV/MediaPipe Demos)**:
    *   **Double Canvas Pattern**: Maintain a separate persistent drawing mask (`canvas_mask`) onto which lines are drawn. Overlay this mask onto the primary camera frame to avoid losing history on new frame reads.
    *   **Fingertip Tracing**: Trace only landmark 8 (index fingertip) for drawing, and use the distance between index and middle fingers as a selector threshold (e.g. to switch to selection/hover modes).
*   **MediaPipe Face Mesh**:
    *   **Sub-Face Topology Selection**: Rather than rendering all 468/478 landmarks (which clutters the screen), target key face landmark subsets (e.g. forehead center for sigils, iris centers for glowing eyes, or nose tip for anchor tracking).
*   **Meme-Gestures (Technical Patterns)**:
    *   **Hand Openness Ratio**: Derive hand openness cleanly by comparing the average distance of finger tips from the wrist center relative to a baseline hand size.
    *   **Mid-palm Anchor**: Compute the geometric centroid of landmarks 0, 5, 9, 13, and 17 to establish a stable palm coordinate for large AR effects (e.g. Doctor Strange-style portals).

---

## 2. What NOT to Borrow

*   **No Memes or Joke Triggers**: Exclude any meme-specific logic, static joke overlays, funny images, sound boards, or sound files. Keep the visual feedback clean and cinematic.
*   **No Direct System Interfacing**: Avoid wrapping system mouse or keyboard emulation (e.g. PyAutoGUI controls) as seen in some virtual painter repos. Keep interactions sandboxed inside the OpenCV drawing canvas.
*   **No Spaghetti Loops**: Refrain from implementing drawing history and canvas clears inline within `app.py`. All rendering must reside in self-contained `BaseEffect` and `BasePower` plugins.

---

## 3. Custom Hand Tracking vs. MediaPipe Gesture Recognizer

*   **Decision**: Maintain our **custom rule-based classification** inside `GestureEngine` as the primary engine layer.
*   **Rationale**:
    1.  **Lightweight & CPU-Friendly**: Custom geometric heuristics (like fingers-extended ratio checks) do not require loading heavy pre-trained TensorFlow Lite models, preventing latency spikes on average systems.
    2.  **No Extra Dependencies**: Keeps the core codebase clean and fully testable without bloating installation packages.
    3.  **Perfect Integration**: Already wired into our typed `EventBus` (`GestureStartedEvent`, `GestureActiveEvent`, `GestureEndedEvent`).
*   **Optional Upgrade**: If complex multi-hand gesture paths (like dynamic circles) are required, we will implement them by buffering custom landmark paths over time rather than swapping to the black-box MediaPipe Gesture Recognizer model.

---

## 4. How to Add Face Tracking Cleanly

```mermaid
graph TD
    A[FrameContext] --> B[FaceTracker]
    B --> C{Face Detected?}
    C -- Yes --> D[FaceResult: Landmarks & Indices]
    C -- No --> E[FaceResult: Detected=False]
    D --> F[PowerManager / HUD / Effects]
```

*   **Vision Adapter**: Create a new class `FaceTracker` in `animevision/vision/face.py` following the `BaseTracker[FaceResult]` protocol.
*   **Result Dataclass**:
    ```python
    @dataclass
    class FaceResult:
        landmarks: list[Landmark]
        detected: bool
    ```
*   **Conditional Processing**:
    *   Add a config option `vision.enable_face`.
    *   In `app.py`, instantiate `FaceTracker` conditionally.
    *   Only update `FaceTracker` if `vision.enable_face` is `True` or the active power requires face inputs (`active_power.needs_face = True`).

---

## 5. How to Add Air Drawing / Magic Drawing Power

*   **Power Plugin**: Add `MagicDrawingPower` in `animevision/powers/magic_drawing/power.py`.
*   **State Machine**:
    *   `IDLE`: No hand detected or hand is at rest.
    *   `DRAWING` (Triggered by `POINT` gesture): Append line segments to the trail.
    *   `HOVER` (Triggered by `PEACE_SIGN` gesture): Show a glowing cursor at the fingertip without drawing.
    *   `CLEAR` (Triggered by `OPEN_PALM` gesture): Dissolve or clear all drawn paths.
*   **Drawing Canvas Effect**: Implement `DrawingEffect` in `animevision/renderer/effects/drawing_effect.py`. It holds a list of paths, each containing a sequence of timed points.
*   **Decay/Fade**: Points will fade over time if `drawing_fade_time > 0.0`. Their alpha decays linearly according to their age.

---

## 6. Fingertip Tracking & Trail Smoothness

*   **OneEuroFilter Tuning**:
    *   Initialize a dedicated high-performance `OneEuroFilter` for the drawing fingertip.
    *   Expose `drawing_smooth_beta` to control the velocity coefficient (higher values decrease lag, lower values decrease jitter).
*   **Sub-frame Spline Interpolation**:
    *   When the finger moves rapidly, linear line segments look jagged.
    *   Implement **Catmull-Rom spline** or **linear step subdivision interpolation** between consecutive frames:
        *   If the distance between the current fingertip pixel and the previous fingertip pixel exceeds `15` pixels, interpolate `K` intermediate points to draw a smooth curve.

---

## 7. Config Settings Needed (`config/default.yaml`)

```yaml
vision:
  enable_face: false            # true to initialize face mesh tracker

powers:
  magic_drawing:
    drawing_color: [80, 220, 255] # BGR color for drawing lines
    drawing_thickness: 4        # line thickness in pixels
    drawing_fade_time: 4.0      # time (seconds) for lines to dissolve (0 = persistent)
    drawing_smooth_beta: 0.05   # beta value for OneEuroFilter smoothing
```

---

## 8. New Files to Create

1.  [`animevision/vision/face.py`](file:///D:/compVision/animevision/vision/face.py): Real-time MediaPipe Face Mesh wrapper.
2.  [`animevision/renderer/effects/drawing_effect.py`](file:///D:/compVision/animevision/renderer/effects/drawing_effect.py): Fading paint lines.
3.  [`animevision/powers/magic_drawing/power.py`](file:///D:/compVision/animevision/powers/magic_drawing/power.py): State orchestration for Air Drawing.
4.  [`tests/test_face_tracker.py`](file:///D:/compVision/tests/test_face_tracker.py): Tests checking tracker bounds.
5.  [`tests/test_magic_drawing.py`](file:///D:/compVision/tests/test_magic_drawing.py): Tests verifying state changes, line addition, and trail decay.

---

## 9. Tests to Add

*   **Face Tracking**:
    *   Test `FaceTracker` returns empty `FaceResult` if MediaPipe solutions API is missing or disabled.
    *   Test correct coordinate mapping for mock landmark values.
*   **Drawing Power**:
    *   Verify `MagicDrawingPower` enters `DRAWING` state on `POINT` gesture start.
    *   Verify `MagicDrawingPower` enters `HOVER` state on `PEACE_SIGN` gesture start.
    *   Verify `MagicDrawingPower` clears trails on `OPEN_PALM` gesture.
    *   Verify that `DrawingEffect` updates points and reduces alpha on update tick.

---

## 10. Manual Verification Checklist

- [ ] Run `python main.py` and press `3` to select "Magic Drawing".
- [ ] Raise your hand in a `POINT` gesture and draw: line should appear smoothed and trace your fingertip.
- [ ] Switch to a `PEACE_SIGN` gesture: drawing stops, a hover indicator appears.
- [ ] Open your palm: lines should trigger a dissolve/fade-out animation and clear.
- [ ] Verify that there are no lag spikes or frame drops during active drawing.
- [ ] Press `D` to toggle debug overlay; ensure everything remains aligned.
- [ ] Press `ESC` to quit cleanly.

---

## 11. Risk & Rollback Plan

*   **Risk**: MediaPipe Face Mesh model size and CPU load.
    *   **Mitigation**: Initialize `FaceTracker` lazily. Do not call `.process()` unless `vision.enable_face` is explicitly set to `True` in config.
*   **Risk**: Memory leak from persistent drawing paths.
    *   **Mitigation**: Restrict maximum path history length to `2000` points.
*   **Rollback**: Standard git-revert of files under `powers/magic_drawing/` and `vision/face.py`. No changes are made to core architecture classes.
