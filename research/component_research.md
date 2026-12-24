# Component Research Notes & Recommendations (`research/component_research.md`)

This document reviews 12 external references to guide the transition from M3 gesture stabilization to the M4 visual rendering and state orchestration architecture.

---

## 1. MediaPipe Hand Landmarker
- **Purpose**: A real-time hand landmark tracking solution that produces 21 3D landmarks (normalized $x, y$ coordinates and relative depth $z$) from video frames.
- **What idea we can borrow**: The topology mapping (indices 0 to 20 representing specific joints, fingertips, and wrists) and coordinates tracking.
- **Copy vs. Adapt vs. Study**: Already adapted and wrapped under `vision/hands.py`.
- **License Risk**: **Apache 2.0** (Permissive, commercial-friendly).
- **AnimeVision Fit**: Foundational layer in `vision/` package.
- **Priority**: **Must-have** (Done).

---

## 2. MediaPipe Gesture Recognizer
- **Purpose**: High-level MediaPipe API for recognizing predefined and custom gesture classifications (e.g. victory, thumbs up, pointing) using embedded ML models.
- **What idea we can borrow**: Classification confidence score mapping.
- **Copy vs. Adapt vs. Study**: **Study only**. We use our own pure rule-based geometry heuristics (e.g., distance ratio checks) for M3. This avoids loading large pre-trained TFLite gesture models, keeping the application lightweight and CPU-friendly.
- **License Risk**: **Apache 2.0** (Permissive).
- **AnimeVision Fit**: Secondary option if rule-based classification becomes too complex for multi-hand compound gestures.
- **Priority**: **Later** (Post-M3).

---

## 3. casiez/OneEuroFilter
- **Purpose**: A speed-biased first-order low-pass filter designed to smooth noisy input coordinates (like hand and pose landmarks) in interactive applications.
- **What idea we can borrow**: Dynamic cutoff frequency adjustment. When velocity is low, the cutoff frequency is low to minimize jitter (static noise). When velocity is high, the cutoff frequency increases to minimize lag (dynamic noise).
- **Copy vs. Adapt vs. Study**: **Adapt algorithm**. Port the OneEuroFilter math into a custom filter utility class under `animevision/utils/filters.py` to smooth out joint coordinates.
- **License Risk**: **BSD-3-Clause / MIT** (Permissive, low risk).
- **AnimeVision Fit**: Landmark preprocessing in `vision/` or interpretation layer. Highly useful to remove visual jitter when drawing laser beams or attaching particles to fingertips.
- **Priority**: **Useful** (Integrate in M3/M4 polish).

---

## 4. kinivi/hand-gesture-recognition-mediapipe
- **Purpose**: A repository utilizing MediaPipe hand landmark detection combined with a Multi-Layer Perceptron (MLP) trained in TensorFlow/Keras to identify static and dynamic signs.
- **What idea we can borrow**: Normalization of landmarks relative to the wrist coordinate, scaling relative to hand size, and training data collection formatting.
- **Copy vs. Adapt vs. Study**: **Study only**. We can study the feature engineering (e.g., converting 2D relative coordinate offsets into a normalized 1D vector).
- **License Risk**: **Apache 2.0** (Permissive).
- **AnimeVision Fit**: Useful guide if we transition to an ML-based classifier in M4+ stretch goals.
- **Priority**: **Later**.

---

## 5. mikhail-vlasenko/grlib
- **Purpose**: A python-based gesture recognition library supporting template matching and classification for static and dynamic hand gestures.
- **What idea we can borrow**: Trajectory tracking and path matching over time to recognize dynamic patterns (e.g., drawing shapes or swipe gestures).
- **Copy vs. Adapt vs. Study**: **Study architecture & Adapt algorithm**. Useful to understand how dynamic movements are recorded, buffered, and compared using distance matching or time-series alignments.
- **License Risk**: **MIT License** (Permissive, low risk).
- **AnimeVision Fit**: Fits into the `core/gesture_engine.py` extension for dynamic gestures (like circular motions or casting trajectories).
- **Priority**: **Later** (When M6/M7 require gesture motion paths).

---

## 6. shaunak99/hand_gesture_recognition
- **Purpose**: MediaPipe tracking mapped to system mouse and keyboard inputs using PyAutoGUI.
- **What idea we can borrow**: Keyboard interfacing and event mapping.
- **Copy vs. Adapt vs. Study**: **Study only**. The design of binding specific gestures to virtual actions is useful.
- **License Risk**: **MIT License** (Permissive).
- **AnimeVision Fit**: Interfacing layer, but since AnimeVision relies on drawing direct overlays in the loop rather than controlling the OS desktop, this is outside the core roadmap.
- **Priority**: **Later** (Out of scope for M4).

---

## 7. pytransitions/transitions
- **Purpose**: A lightweight, object-oriented state machine implementation in Python supporting entry/exit callbacks and transition guards.
- **What idea we can borrow**: Declarative definition of states, transition events, and automatic event callback dispatching.
- **Copy vs. Adapt vs. Study**: **Study architecture only**. Adding it as an external dependency is unnecessary because `animevision/core/app_state.py` already implements a custom, lightweight, event-driven state machine that is tightly integrated with the core event bus.
- **License Risk**: **MIT License** (Permissive).
- **AnimeVision Fit**: States in `core/app_state.py`.
- **Priority**: **Later** (Maintain custom FSM instead to avoid heavy dependencies).

---

## 8. python-statemachine
- **Purpose**: A declarative state machine framework in Python with clean state modeling classes.
- **What idea we can borrow**: Clear separation of states and transition triggers inside classes using class decorators or descriptors.
- **Copy vs. Adapt vs. Study**: **Study architecture only** (same reasoning as `pytransitions`).
- **License Risk**: **MIT License** (Permissive).
- **AnimeVision Fit**: Reference for clean state machine structures.
- **Priority**: **Later**.

---

## 9. Twice-Ice/Pygame-Particle-System
- **Purpose**: A simple particle effects engine for Pygame.
- **What idea we can borrow**: Lifetime decay, color interpolation (e.g., shifting from blue to red as particle age increases), and basic Euler physics (velocity + gravity + wind).
- **Copy vs. Adapt vs. Study**: **Study & Adapt algorithm**. Our `renderer/particles.py` already manages particles using a pre-allocated pool (avoiding per-frame allocations) to prevent garbage collection hiccups.
- **License Risk**: **MIT License** (Permissive).
- **AnimeVision Fit**: Core rendering layer in `renderer/particles.py`.
- **Priority**: **Must-have** (Done, but useful for M4 particle physics refinement).

---

## 10. jaynewey/bubbles
- **Purpose**: A lightweight particle effects engine designed for floating bubbles or ambient drifting circles.
- **What idea we can borrow**: Sinusoidal horizontal oscillation (swaying movement) and vertical buoyancy drift to make particles look organic and fluid.
- **Copy vs. Adapt vs. Study**: **Adapt algorithm**. We can implement a math-based sine wave displacement in our particle update loop.
- **License Risk**: **MIT License** (Permissive).
- **AnimeVision Fit**: Ambient effect options in `renderer/particles.py` for future liquid/water powers (e.g., water breathing).
- **Priority**: **Later** (Useful when adding special fluid powers).

---

## 11. Pygame Sprite Module
- **Purpose**: Standard game object container (`Sprite`) and manager (`Group`) in Pygame.
- **What idea we can borrow**: The `Group.update()` and `Group.draw()` patterns to manage dynamic visual entities in a unified collection.
- **Copy vs. Adapt vs. Study**: **Study architecture**. We draw directly onto OpenCV canvases (NumPy arrays) rather than Pygame Surfaces, so we cannot use Pygame classes directly. However, implementing an `EffectGroup` that holds visual effect instances and batch updates/draws them is a clean OOP pattern.
- **License Risk**: **LGPL** (Copying Pygame code has LGPL restrictions; study only).
- **AnimeVision Fit**: Rendering pipeline in `renderer/effect_engine.py`.
- **Priority**: **Useful** (In M4 to organize complex render layers).

---

## 12. OpenCV Alpha Blending Examples
- **Purpose**: Methods for overlaying transparent PNGs/RGBA layers on BGR background (e.g. using `cv2.addWeighted` or mask-based pixel slicing).
- **What idea we can borrow**: Slicing and vectorizing alpha calculations in NumPy for maximum speed:
  $$\text{output} = \text{overlay} \times \alpha + \text{background} \times (1 - \alpha)$$
- **Copy vs. Adapt vs. Study**: **Adapt algorithm**. Use vectorized NumPy operations (e.g., slicing `overlay[:, :, 3]` as a mask) rather than nested loops or slow per-pixel iterations.
- **License Risk**: **Public Domain / BSD** (Safe).
- **AnimeVision Fit**: Overlay compositing in `renderer/effect_engine.py`.
- **Priority**: **Must-have** (Done).
