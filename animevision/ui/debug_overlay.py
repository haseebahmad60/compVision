"""Debug overlay for M2 vision results."""

from __future__ import annotations

from typing import Any

import numpy as np

from animevision.core.performance_monitor import PerformanceMonitor
from animevision.gesture.gesture_types import GestureResult, GestureType
from animevision.utils.geometry import landmark_to_pixel
from animevision.vision.hands import HandResult
from animevision.vision.pose import PoseResult

__all__ = ["DebugOverlay"]

_HAND_COLOR = (255, 235, 120)
_HAND_LINE_COLOR = (255, 185, 70)
_POSE_COLOR = (255, 120, 235)
_POSE_LINE_COLOR = (210, 75, 180)
_SKELETON_EDGE = (18, 28, 36)
_PANEL_BG = (18, 24, 32)

_TEXT_COLOR = (255, 255, 255)
_MUTED_TEXT_COLOR = (190, 210, 220)

_HAND_CONNECTIONS = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (17, 18),
    (18, 19),
    (19, 20),
    (0, 17),
)
_POSE_CONNECTIONS = (
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (11, 23),
    (12, 24),
    (23, 24),
    (23, 25),
    (25, 27),
    (27, 29),
    (29, 31),
    (24, 26),
    (26, 28),
    (28, 30),
    (30, 32),
    (0, 11),
    (0, 12),
)


class DebugOverlay:
    """Draw tracker landmarks and status onto a BGR frame."""

    def draw(
        self,
        frame: np.ndarray,
        hands: list[HandResult],
        pose: PoseResult | None,
        perf: PerformanceMonitor | None = None,
        gestures: list[GestureResult] | None = None,
    ) -> None:
        """Draw landmarks and tracker status."""
        import cv2

        height, width = frame.shape[:2]
        for index, hand in enumerate(hands):
            self._draw_connections(
                cv2, frame, hand.landmarks, width, height, _HAND_CONNECTIONS, _HAND_LINE_COLOR, 2
            )
            self._draw_points(cv2, frame, hand.landmarks, width, height, _HAND_COLOR, 4)
            self._draw_hand_label(cv2, frame, hand, index, width, height)
        if pose is not None and pose.detected:
            self._draw_connections(
                cv2, frame, pose.landmarks, width, height, _POSE_CONNECTIONS, _POSE_LINE_COLOR, 2
            )
            self._draw_points(cv2, frame, pose.landmarks, width, height, _POSE_COLOR, 3)
        lines = self.status_lines(hands, pose, perf, gestures)
        panel_height = 18 + len(lines) * 24
        cv2.rectangle(frame, (8, 94), (330, 94 + panel_height), _PANEL_BG, -1)
        cv2.rectangle(frame, (8, 94), (330, 94 + panel_height), (80, 120, 150), 1)
        for row, text in enumerate(lines):
            color = _TEXT_COLOR if row < 3 else _MUTED_TEXT_COLOR
            cv2.putText(
                frame,
                text,
                (16, 116 + row * 24),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                color,
                1,
                cv2.LINE_AA,
            )

    @staticmethod
    def status_lines(
        hands: list[HandResult],
        pose: PoseResult | None,
        perf: PerformanceMonitor | None = None,
        gestures: list[GestureResult] | None = None,
    ) -> list[str]:
        """Return human-readable status lines for tests and drawing."""
        hand_conf = max((hand.confidence for hand in hands), default=0.0)
        pose_status = "detected" if pose is not None and pose.detected else "not detected"
        labels = ", ".join(f"{hand.handedness} {hand.confidence:.2f}" for hand in hands) or "none"
        motion = max(
            ((hand.velocity_pixel[0] ** 2 + hand.velocity_pixel[1] ** 2) ** 0.5 for hand in hands),
            default=0.0,
        )
        lines = [
            f"Hands detected: {len(hands)}  max confidence: {hand_conf:.2f}",
            f"Hand labels: {labels}",
            f"Hand motion: {motion:.0f} px/s",
            f"Pose: {pose_status}",
            *DebugOverlay._gesture_lines(gestures or []),
            "Landmarks: hands + pose skeleton",
            "Controls: ESC quit, F1/D toggle overlay",
        ]
        if perf is not None:
            lines.insert(0, f"FPS: {perf.fps():.1f}")
        return lines

    @staticmethod
    def _gesture_lines(gestures: list[GestureResult]) -> list[str]:
        if not gestures:
            return ["Gestures: none"]
        lines: list[str] = []
        for result in gestures:
            label = "None" if result.gesture is GestureType.UNKNOWN else result.gesture.label
            stability = "stable" if result.stable else "warming"
            lines.append(
                f"{result.handedness}: {label}  conf {result.confidence:.2f}  "
                f"{stability} {result.frame_count}"
            )
        return lines

    @staticmethod
    def _draw_points(
        cv2_module: Any,
        frame: np.ndarray,
        landmarks: list[Any],
        width: int,
        height: int,
        color: tuple[int, int, int],
        radius: int,
    ) -> None:
        fingertip_indices = {4, 8, 12, 16, 20}
        for index, landmark in enumerate(landmarks):
            point = landmark_to_pixel(landmark, width, height)
            point_radius = radius + 1 if index in fingertip_indices else radius
            cv2_module.circle(
                frame, point, point_radius + 2, _SKELETON_EDGE, -1, cv2_module.LINE_AA
            )
            cv2_module.circle(frame, point, point_radius, color, -1, cv2_module.LINE_AA)
            cv2_module.circle(frame, point, max(1, point_radius // 2), _TEXT_COLOR, -1)

    @staticmethod
    def _draw_connections(
        cv2_module: Any,
        frame: np.ndarray,
        landmarks: list[Any],
        width: int,
        height: int,
        connections: tuple[tuple[int, int], ...],
        color: tuple[int, int, int],
        thickness: int,
    ) -> None:
        for start, end in connections:
            if start < len(landmarks) and end < len(landmarks):
                start_point = landmark_to_pixel(landmarks[start], width, height)
                end_point = landmark_to_pixel(landmarks[end], width, height)
                cv2_module.line(
                    frame,
                    start_point,
                    end_point,
                    _SKELETON_EDGE,
                    thickness + 3,
                    cv2_module.LINE_AA,
                )
                cv2_module.line(
                    frame,
                    start_point,
                    end_point,
                    color,
                    thickness,
                    cv2_module.LINE_AA,
                )

    @staticmethod
    def _draw_hand_label(
        cv2_module: Any,
        frame: np.ndarray,
        hand: HandResult,
        index: int,
        width: int,
        height: int,
    ) -> None:
        if not hand.landmarks:
            return
        x, y = landmark_to_pixel(hand.landmarks[0], width, height)
        label = f"{index + 1}: {hand.handedness} {hand.confidence:.2f}"
        cv2_module.putText(
            frame,
            label,
            (max(8, x - 24), max(24, y - 12)),
            cv2_module.FONT_HERSHEY_SIMPLEX,
            0.55,
            _HAND_COLOR,
            2,
            cv2_module.LINE_AA,
        )
