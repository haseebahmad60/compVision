"""The Director that wires M1 subsystems and owns the OpenCV window."""

from __future__ import annotations

import logging
import math
import random

from animevision.animation import AnimationController, Tween
from animevision.core.app_state import AppState, AppStateMachine
from animevision.core.asset_loader import AssetLoader
from animevision.core.camera_manager import CameraManager, FakeCamera
from animevision.core.config_manager import ConfigManager
from animevision.core.events import (
    CameraDroppedEvent,
    Event,
    EventBus,
    FrameReadyEvent,
    GestureEndedEvent,
    GestureStartedEvent,
    ShutdownEvent,
    StartupEvent,
)
from animevision.core.frame_pipeline import FramePipeline
from animevision.core.performance_monitor import PerformanceMonitor
from animevision.gesture.gesture_engine import GestureEngine
from animevision.gesture.gesture_types import GestureResult, GestureType
from animevision.renderer import DebugBurstEffect, EffectEngine, EffectManager, ParticleSystem
from animevision.renderer.hud.status_hud import StatusHud
from animevision.ui.debug_overlay import DebugOverlay
from animevision.utils.easing import ease_out_cubic
from animevision.utils.logger import configure_logging, get_logger
from animevision.vision.hands import HandTracker
from animevision.vision.pose import PoseResult, PoseTracker

__all__ = ["App"]

logger = get_logger(__name__)

_WINDOW_TITLE = "AnimeVision AI"
_KEY_POLL_MS = 30
_ESC_KEY = 27
_SPACE_KEY = 32
# F1 in OpenCV on Windows: cv2.waitKey() & 0xFF == 112 (0x70).
# On some Windows setups the scan code is not delivered reliably so we also
# accept 'D' (0x64 / 100) as a documented fallback toggle.
_F1_KEY = 112
_D_KEY = ord("d")  # fallback overlay toggle — reliable on all platforms
_DEMO_FRAME_LIMIT = 120



class App:
    """Application root. Owns the lifecycle loop and shared M1 services.

    Attributes:
        bus: The central EventBus shared with all subsystems.
        fsm: The AppStateMachine guarding lifecycle transitions.
    """

    def __init__(
        self,
        config_path: str = "config/default.yaml",
        powers_path: str = "config/powers.yaml",
        demo: bool = False,
        demo_frames: int | None = None,
    ) -> None:
        """Configure logging and construct M1 core plumbing.

        Args:
            config_path: Path to the default config file.
            powers_path: Path to power selection overrides.
            demo: Use ``FakeCamera`` instead of a real webcam.
            demo_frames: Optional frame limit for deterministic demo runs.
        """
        configure_logging(level=logging.INFO, log_dir="data/logs")

        self.config_path = config_path
        self.powers_path = powers_path
        self.demo = demo
        self.demo_frames = _DEMO_FRAME_LIMIT if demo and demo_frames is None else demo_frames
        self.bus = EventBus()
        self.fsm = AppStateMachine(self.bus)
        self.config = ConfigManager(config_path, powers_path)
        self.assets = AssetLoader()
        self._debug_overlay = bool(self.config.get("debug", False))

    def run(self) -> None:
        """Run the M1 camera pipeline until ESC, window-close, or demo limit."""
        self.bus.publish(StartupEvent())
        self.fsm.transition(AppState.RUNNING)
        logger.info("AnimeVision started. Press ESC to quit.")

        try:
            self._run_window_loop()
        finally:
            self._shutdown()

    def _run_window_loop(self) -> None:
        """Open the OpenCV window and drive the M1 frame loop."""
        try:
            import cv2
            import numpy as np
        except ImportError:
            logger.warning(
                "opencv-python not installed; skipping window loop. "
                "Install requirements with: pip install -r requirements.txt"
            )
            return

        camera_cfg = self.config.config.camera
        camera = self._create_camera()
        pipeline = FramePipeline(mirror=camera_cfg.mirror)
        perf = PerformanceMonitor(self.config.config.performance.warn_stage_ms)
        hud = StatusHud(perf)
        debug_overlay = DebugOverlay()
        gesture_engine = GestureEngine(self.config, self.bus)
        vision_cfg = self.config.config.vision
        renderer_cfg = self.config.config.renderer
        effect_engine = EffectEngine((camera_cfg.width, camera_cfg.height))
        particle_system = ParticleSystem(max_particles=renderer_cfg.max_particles)
        effect_manager = EffectManager()
        active_effects: dict[str, DebugBurstEffect] = {}

        def handle_gesture_started(event: Event) -> None:
            if isinstance(event, GestureStartedEvent) and event.gesture is GestureType.OPEN_PALM:
                effect = DebugBurstEffect(particle_system)
                effect_manager.spawn(effect)
                active_effects[event.handedness] = effect

        def handle_gesture_ended(event: Event) -> None:
            if isinstance(event, GestureEndedEvent) and event.handedness in active_effects:
                active_effects[event.handedness].stop()
                active_effects.pop(event.handedness, None)

        self.bus.subscribe(GestureStartedEvent, handle_gesture_started)
        self.bus.subscribe(GestureEndedEvent, handle_gesture_ended)

        anim_controller = AnimationController()
        debug_x = [0.0]  # mutable container for tween value
        dropped_frame = np.zeros((camera_cfg.height, camera_cfg.width, 3), dtype=np.uint8)



        try:
            camera.start()
        except RuntimeError as exc:
            logger.error("%s", exc)
            return

        cv2.namedWindow(_WINDOW_TITLE, cv2.WINDOW_NORMAL)
        hand_tracker: HandTracker | None = None
        pose_tracker: PoseTracker | None = None
        try:
            hand_tracker = HandTracker(
                max_num_hands=vision_cfg.max_num_hands,
                min_detection_conf=vision_cfg.min_detection_confidence,
                min_tracking_conf=vision_cfg.min_tracking_confidence,
                model_complexity=vision_cfg.model_complexity,
                smooth_landmarks=vision_cfg.smooth_landmarks,
                one_euro_mincutoff=vision_cfg.one_euro_mincutoff,
                one_euro_beta=vision_cfg.one_euro_beta,
                one_euro_dcutoff=vision_cfg.one_euro_dcutoff,
            )
            pose_tracker = PoseTracker(
                min_detection_conf=vision_cfg.min_detection_confidence,
                min_tracking_conf=vision_cfg.min_tracking_confidence,
                model_complexity=vision_cfg.model_complexity,
                smooth_landmarks=vision_cfg.smooth_landmarks,
                one_euro_mincutoff=vision_cfg.one_euro_mincutoff,
                one_euro_beta=vision_cfg.one_euro_beta,
                one_euro_dcutoff=vision_cfg.one_euro_dcutoff,
            )

            frames_seen = 0
            while self.fsm.state is AppState.RUNNING:
                perf.tic("read")
                raw = camera.read()
                perf.toc("read")

                if raw is None:
                    self.bus.publish(CameraDroppedEvent(reason="read returned no frame"))
                    display_frame = dropped_frame
                    hands = []
                    pose: PoseResult | None = None
                    gestures: list[GestureResult] = []
                    self._draw_camera_drop(cv2, display_frame)
                else:
                    perf.tic("pipeline")
                    frame_ctx = pipeline.process(raw)
                    perf.toc("pipeline")
                    perf.tic("hands")
                    hands = hand_tracker.update(frame_ctx)
                    perf.toc("hands")
                    run_pose = vision_cfg.enable_pose or self._debug_overlay
                    if run_pose:
                        perf.tic("pose")
                        pose = pose_tracker.update(frame_ctx)
                        perf.toc("pose")
                    else:
                        pose = PoseResult(landmarks=[], detected=False)
                    perf.tic("gestures")
                    gestures = gesture_engine.evaluate(hands)
                    for hand in hands:
                        if hand.detected and hand.handedness in active_effects:
                            x, y = hand.wrist_pixel
                            active_effects[hand.handedness].update_position(x, y)
                    perf.toc("gestures")
                    self.bus.publish(
                        FrameReadyEvent(
                            frame_index=frame_ctx.frame_index,
                            timestamp=frame_ctx.timestamp,
                            dt=frame_ctx.dt,
                        )
                    )
                    dt = frame_ctx.dt
                    anim_controller.update(dt)
                    particle_system.update(dt)
                    effect_manager.update(dt)

                    effect_engine.clear_overlay()
                    particle_system.draw(effect_engine.overlay_rgba)
                    effect_manager.draw(effect_engine.overlay_rgba)
                    if debug_x[0] > 0.0:
                        cv2.circle(effect_engine.overlay_rgba, (int(debug_x[0]), 60), 8, (0, 0, 255, 255), -1)

                    display_frame = effect_engine.compose(frame_ctx.image_bgr)



                perf.mark_frame()
                hud.draw(display_frame)
                if self._debug_overlay:
                    debug_overlay.draw(display_frame, hands, pose, perf, gestures)
                cv2.imshow(_WINDOW_TITLE, display_frame)

                key = cv2.waitKey(_KEY_POLL_MS) & 0xFF
                if key in (_F1_KEY, _D_KEY):
                    self._debug_overlay = not self._debug_overlay
                elif key == _SPACE_KEY:
                    cx = camera_cfg.width / 2
                    cy = camera_cfg.height / 2
                    for _ in range(30):
                        angle = random.uniform(0, 2 * math.pi)
                        speed = random.uniform(50, 250)
                        vx = math.cos(angle) * speed
                        vy = math.sin(angle) * speed
                        life = random.uniform(0.5, 1.2)
                        size = random.uniform(3, 8)
                        color = (random.randint(50, 255), random.randint(50, 255), random.randint(50, 255))
                        particle_system.spawn(cx, cy, vx, vy, life, color, size, fade=True)

                    # Start a tween to slide a red dot across the screen
                    anim_controller.start(
                        Tween(
                            start_val=0.0,
                            end_val=float(camera_cfg.width),
                            duration=1.2,
                            easing_fn=ease_out_cubic,
                            callback=lambda val: debug_x.__setitem__(0, val),
                            on_complete=lambda: debug_x.__setitem__(0, 0.0),
                        )
                    )
                if key == _ESC_KEY or not self._window_is_open(cv2):
                    break
                frames_seen += 1
                if self.demo_frames is not None and frames_seen >= self.demo_frames:
                    break
        finally:
            if hand_tracker is not None:
                hand_tracker.close()
            if pose_tracker is not None:
                pose_tracker.close()
            camera.release()
            cv2.destroyAllWindows()

    def _create_camera(self) -> CameraManager | FakeCamera:
        """Create the configured real or fake camera."""
        camera_cfg = self.config.config.camera
        if self.demo:
            return FakeCamera(width=camera_cfg.width, height=camera_cfg.height, fps=camera_cfg.fps)
        return CameraManager(
            index=camera_cfg.index,
            width=camera_cfg.width,
            height=camera_cfg.height,
            fps=camera_cfg.fps,
        )

    @staticmethod
    def _draw_camera_drop(cv2_module: object, frame: object) -> None:
        """Draw a camera-drop message onto a reusable frame."""
        frame.fill(0)
        cv2_module.putText(
            frame,
            "Camera frame unavailable",
            (24, 52),
            cv2_module.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 220, 255),
            2,
            cv2_module.LINE_AA,
        )

    @staticmethod
    def _window_is_open(cv2_module: object) -> bool:
        """Return False when the OpenCV window has been closed or destroyed."""
        try:
            return cv2_module.getWindowProperty(_WINDOW_TITLE, 0) >= 0
        except cv2_module.error:
            return False

    def _shutdown(self) -> None:
        """Transition to SHUTTING_DOWN and publish the shutdown event."""
        if self.fsm.state is not AppState.SHUTTING_DOWN:
            self.fsm.transition(AppState.SHUTTING_DOWN)
        self.bus.publish(ShutdownEvent())
        logger.info("AnimeVision shutdown complete.")

    def shutdown(self) -> None:
        """Public shutdown hook. Callable externally by future integrations."""
        self._shutdown()
