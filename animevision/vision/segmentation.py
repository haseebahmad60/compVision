"""Optional Tasks-based asynchronous ImageSegmenter adapter."""

from __future__ import annotations

import logging

import cv2
import numpy as np

__all__ = ["SilhouetteSegmenter"]

logger = logging.getLogger(__name__)


class SilhouetteSegmenter:
    """Tasks-based ImageSegmenter running asynchronously in live-stream mode."""

    def __init__(self, model_path: str | None = None, enable: bool = False) -> None:
        """Create the segmenter.

        Args:
            model_path: Path to the TFLite model asset.
            enable: Feature flag to toggle activation.
        """
        self.enabled = enable and (model_path is not None)
        self._model_path = model_path
        self._segmenter = None
        self._last_mask: np.ndarray | None = None

        if self.enabled:
            self._init_segmenter()

    def _init_segmenter(self) -> None:
        try:
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision

            def result_callback(result, output_image, timestamp_ms: int) -> None:
                del output_image, timestamp_ms
                if result.category_mask:
                    # Retrieve mask as a 2D numpy array
                    self._last_mask = result.category_mask.numpy_view()

            base_options = python.BaseOptions(model_asset_path=self._model_path)
            options = vision.ImageSegmenterOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.LIVE_STREAM,
                output_category_mask=True,
                result_callback=result_callback,
            )
            self._segmenter = vision.ImageSegmenter.create_from_options(options)
            logger.info("Asynchronous ImageSegmenter initialized successfully.")
        except Exception as exc:
            self.enabled = False
            logger.warning("Failed to initialize ImageSegmenter (segmentation disabled): %s", exc)

    def process_async(self, frame_bgr: np.ndarray, timestamp_ms: int) -> None:
        """Submit a frame to ImageSegmenter asynchronously.

        Args:
            frame_bgr: Raw camera BGR frame.
            timestamp_ms: Monotonically increasing frame timestamp in milliseconds.
        """
        if not self.enabled or self._segmenter is None:
            return

        try:
            import mediapipe as mp
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
            # Submit to async task runner
            self._segmenter.segment_async(mp_image, timestamp_ms)
        except Exception as exc:
            logger.debug("Failed to process frame asynchronously: %s", exc)

    def get_mask(self) -> np.ndarray | None:
        """Return the latest category mask (human pixels = 1 or >0.5, bg = 0)."""
        return self._last_mask

    def close(self) -> None:
        """Close the segmenter tasks runner and release resources."""
        if self._segmenter is not None:
            try:
                self._segmenter.close()
            except Exception as exc:
                logger.debug("Error closing ImageSegmenter: %s", exc)
            self._segmenter = None
            self._last_mask = None
