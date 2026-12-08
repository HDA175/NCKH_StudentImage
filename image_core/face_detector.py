"""YuNet face detection wrapper using OpenCV's FaceDetectorYN API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .config import FACE_DETECTION_MAX_EDGE, MODEL_PATH


class FaceModelError(RuntimeError):
    """Raised when the YuNet model cannot be loaded or executed."""


class YuNetFaceDetector:
    def __init__(self, model_path: str | Path = MODEL_PATH, score_threshold: float = 0.70):
        self.model_path = Path(model_path)
        if not self.model_path.is_file():
            raise FaceModelError(
                f"Không tìm thấy model YuNet: {self.model_path}. "
                "Hãy chạy scripts\\download_yunet_model.ps1 trước khi xử lý ảnh thẻ hoặc ảnh minh chứng."
            )
        if not hasattr(cv2, "FaceDetectorYN_create"):
            raise FaceModelError(
                "OpenCV hiện tại không có FaceDetectorYN. Hãy cài opencv-contrib-python-headless phiên bản 4.x."
            )
        try:
            self.detector = cv2.FaceDetectorYN_create(
                str(self.model_path), "", (320, 320), score_threshold, 0.3, 5000
            )
        except cv2.error as exc:
            raise FaceModelError(f"Không thể khởi tạo YuNet: {exc}") from exc

    def detect(self, image_rgb: np.ndarray) -> list[dict[str, Any]]:
        """Return bounding boxes and confidence scores for all detected faces."""
        if image_rgb.ndim != 3 or image_rgb.shape[2] != 3:
            raise FaceModelError("Ảnh đưa vào YuNet phải là ảnh RGB 3 kênh.")
        height, width = image_rgb.shape[:2]
        image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
        scale = min(1.0, FACE_DETECTION_MAX_EDGE / max(width, height))
        if scale < 1.0:
            detection_width = max(1, round(width * scale))
            detection_height = max(1, round(height * scale))
            image_bgr = cv2.resize(
                image_bgr,
                (detection_width, detection_height),
                interpolation=cv2.INTER_AREA,
            )
        else:
            detection_width, detection_height = width, height
        try:
            self.detector.setInputSize((detection_width, detection_height))
            _, detections = self.detector.detect(image_bgr)
        except cv2.error as exc:
            raise FaceModelError(f"YuNet không xử lý được ảnh: {exc}") from exc

        results: list[dict[str, Any]] = []
        if detections is None:
            return results
        inverse_scale = 1.0 / scale
        for row in detections:
            x, y, box_width, box_height = [
                int(round(float(value) * inverse_scale)) for value in row[:4]
            ]
            results.append(
                {
                    "x": max(0, x),
                    "y": max(0, y),
                    "width": max(0, box_width),
                    "height": max(0, box_height),
                    "confidence": float(row[-1]),
                }
            )
        return results

