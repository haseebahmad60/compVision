"""The Director — wires subsystems and runs the application loop.

M0 scope (per IMPLEMENTATION_GUIDE.md Milestone 0)
--------------------------------------------------
At M0 the App is a *thin stub*: it configures logging, creates an EventBus and
AppStateMachine, transitions STARTUP -> RUNNING, opens a single OpenCV window,
waits for ESC / window-close, then transitions to SHUTTING_DOWN and exits
cleanly. No camera, vision, gestures, powers, or rendering logic yet — those
arrive at M1+.

The wiring here is deliberately complete (EventBus -> AppStateMachine -> App)
so that M1 can drop real subsystems into place without restructuring.
"""

from __future__ import annotations

import logging

from animevision.core.app_state import AppState, AppStateMachine
from animevision.core.events import EventBus, ShutdownEvent, StartupEvent
from animevision.utils.logger import configure_logging, get_logger

__all__ = ["App"]

logger = get_logger(__name__)

# Window title shown by ``cv2.imshow`` at M0. Real overlays arrive at M1.
_WINDOW_TITLE = "AnimeVision AI"

# Poll interval (ms) for ``cv2.waitKey``. At M0 we only need to detect ESC /
# window-close, so a slightly longer wait keeps CPU usage near zero while idle.
_KEY_POLL_MS = 30

# ESC keycode returned by cv2.waitKey on all platforms.
_ESC_KEY = 27


class App:
    """Application root. Owns the lifecycle loop and the EventBus.

    Attributes:
        bus: The central EventBus (PF4) shared with all subsystems.
        fsm: The AppStateMachine (PF5) guarding lifecycle transitions.
    """

    def __init__(self, config_path: str = "config/default.yaml") -> None:
        """Configure logging and construct core plumbing.

        Args:
            config_path: Path to the default config file. Not parsed at M0;
                reserved for ConfigManager at M1.
        """
        # Logging is configured exactly once across the process. The data/
        # folder is created lazily by configure_logging if it doesn't exist.
        configure_logging(level=logging.INFO, log_dir="data/logs")

        self.config_path = config_path
        self.bus = EventBus()
        self.fsm = AppStateMachine(self.bus)

    def run(self) -> None:
        """Run the M0 lifecycle: STARTUP -> RUNNING -> SHUTTING_DOWN.

        At M0 the "loop" simply opens a window and waits for the user to close
        it (ESC or window-close). M1 replaces this with the real per-frame
        camera pipeline.
        """
        self.bus.publish(StartupEvent())
        self.fsm.transition(AppState.RUNNING)
        logger.info("AnimeVision started (M0 skeleton). Press ESC to quit.")

        # --- M0 window loop ------------------------------------------------
        # Wrapped in try/finally so shutdown always runs even if the window
        # backend raises. cv2 is imported lazily so M0 unit tests that don't
        # need the window can import ``App`` without opencv installed.
        try:
            self._run_window_loop()
        finally:
            self._shutdown()

    def _run_window_loop(self) -> None:
        """Open a placeholder window and block until ESC / window-close.

        Isolated so it can be replaced wholesale at M1 with the real pipeline.
        """
        try:
            import cv2  # local import: heavy, optional for headless tests
        except ImportError:
            logger.warning(
                "opencv-python not installed; skipping window loop. "
                "Install requirements with: pip install -r requirements.txt"
            )
            return

        cv2.namedWindow(_WINDOW_TITLE, cv2.WINDOW_NORMAL)
        try:
            while self.fsm.state is AppState.RUNNING:
                self._show_placeholder_frame(cv2)
                key = cv2.waitKey(_KEY_POLL_MS) & 0xFF
                # ESC or window closed by the user both break the loop.
                if key == _ESC_KEY or cv2.getWindowProperty(_WINDOW_TITLE, 0) < 0:
                    break
        finally:
            cv2.destroyAllWindows()

    def _show_placeholder_frame(self, cv2_module: object) -> None:
        """Draw the M0 placeholder frame into the OpenCV window."""
        import numpy as np

        frame = np.zeros((360, 640, 3), dtype=np.uint8)
        cv2_module.putText(
            frame,
            "AnimeVision AI - M0",
            (40, 170),
            cv2_module.FONT_HERSHEY_SIMPLEX,
            1.0,
            (255, 255, 255),
            2,
            cv2_module.LINE_AA,
        )
        cv2_module.putText(
            frame,
            "Press ESC to quit",
            (40, 220),
            cv2_module.FONT_HERSHEY_SIMPLEX,
            0.8,
            (180, 220, 255),
            2,
            cv2_module.LINE_AA,
        )
        cv2_module.imshow(_WINDOW_TITLE, frame)

    def _shutdown(self) -> None:
        """Transition to SHUTTING_DOWN and publish the shutdown event."""
        if self.fsm.state is not AppState.SHUTTING_DOWN:
            self.fsm.transition(AppState.SHUTTING_DOWN)
        self.bus.publish(ShutdownEvent())
        logger.info("AnimeVision shutdown complete.")

    def shutdown(self) -> None:
        """Public shutdown hook. Callable externally (e.g. signal handlers)."""
        self._shutdown()
