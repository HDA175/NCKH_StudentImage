"""Public image-processing entry point used by the demo and the benchmark."""

from __future__ import annotations

from io import BytesIO
from functools import lru_cache
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from .config import (
    EVIDENCE_FACE_SCORE_THRESHOLD,
    EVIDENCE_MAX_EDGE,
    ID_PHOTO_SIZE,
    MAX_OUTPUT_BYTES,
    MODEL_PATH,
)
from .face_detector import FaceModelError, YuNetFaceDetector
from .validator import ImageValidationError, validate_image_bytes


@lru_cache(maxsize=4)
def _get_detector(model_path: str, score_threshold: float = 0.70) -> YuNetFaceDetector:
    """Reuse YuNet model sessions when a worker handles multiple images."""
    return YuNetFaceDetector(model_path, score_threshold=score_threshold)


def _face_centered_3x4_crop(image: Image.Image, face: dict[str, Any]) -> Image.Image:
    """Crop a portrait 3:4 frame around the detected face, keeping it in-frame."""
    image_width, image_height = image.size
    face_x, face_y = face["x"], face["y"]
    face_width, face_height = face["width"], face["height"]
    center_x = face_x + face_width / 2
    center_y = face_y + face_height / 2

    crop_height = min(float(image_height), max(face_height * 2.8, face_width * 3.2))
    crop_width = crop_height * 3 / 4
    if crop_width > image_width:
        crop_width = float(image_width)
        crop_height = crop_width * 4 / 3

    left = center_x - crop_width / 2
    top = center_y - crop_height * 0.43
    left = min(max(0.0, left), image_width - crop_width)
    top = min(max(0.0, top), image_height - crop_height)
    right, bottom = left + crop_width, top + crop_height
    return image.crop((int(left), int(top), int(right), int(bottom)))


def _resize_evidence(image: Image.Image) -> Image.Image:
    width, height = image.size
    longest_edge = max(width, height)
    if longest_edge <= EVIDENCE_MAX_EDGE:
        return image
    scale = EVIDENCE_MAX_EDGE / longest_edge
    new_size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return image.resize(new_size, Image.Resampling.LANCZOS)


def _encode_under_limit(image: Image.Image, max_bytes: int = MAX_OUTPUT_BYTES) -> tuple[bytes, int, int]:
    """Encode JPEG and progressively lower quality/size until below max_bytes."""
    working = image.convert("RGB")
    qualities = (90, 85, 80, 75, 70, 65, 60, 55, 50, 45, 40, 35)

    for _ in range(12):
        for quality in qualities:
            buffer = BytesIO()
            working.save(buffer, format="JPEG", quality=quality, optimize=True, progressive=True)
            payload = buffer.getvalue()
            if len(payload) < max_bytes:
                return payload, quality, len(payload)
        width, height = working.size
        if min(width, height) <= 256:
            break
        new_size = (max(1, round(width * 0.9)), max(1, round(height * 0.9)))
        working = working.resize(new_size, Image.Resampling.LANCZOS)

    raise ValueError(
        f"Không thể nén ảnh xuống dưới {max_bytes} bytes mà vẫn giữ kích thước tối thiểu."
    )


def _failure(code: str, message: str, started: float, **details: Any) -> dict[str, Any]:
    return {
        "success": False,
        "code": code,
        "message": message,
        "image_bytes": None,
        "format": None,
        "width": None,
        "height": None,
        "size_bytes": None,
        "original_size_bytes": None,
        "face_count": details.pop("face_count", None),
        "faces": details.pop("faces", []),
        "processing_ms": round((perf_counter() - started) * 1000, 2),
        **details,
    }


def process_image(
    image_bytes: bytes,
    image_type: str,
    *,
    model_path: str | Path | None = None,
    max_output_bytes: int = MAX_OUTPUT_BYTES,
) -> dict[str, Any]:
    """Standardize an image.

    Args:
        image_bytes: Original uploaded image bytes.
        image_type: ``"id_card"`` for a student portrait or ``"evidence"`` for
            an activity/evidence image. Aliases ``"anh_the"`` and
            ``"minh_chung"`` are also accepted.
        model_path: Optional path to the YuNet ONNX model.
        max_output_bytes: Strict upper bound for encoded JPEG output.

    Returns:
        A dictionary with success/error information, output bytes, dimensions,
        output size, face detections and processing time. The function does not
        write uploaded images to disk.
    """
    started = perf_counter()
    normalized_type = str(image_type).strip().lower()
    type_aliases = {
        "id_card": "id_card",
        "id": "id_card",
        "anh_the": "id_card",
        "student_id": "id_card",
        "evidence": "evidence",
        "minh_chung": "evidence",
        "activity": "evidence",
    }
    normalized_type = type_aliases.get(normalized_type, "")
    if not normalized_type:
        return _failure(
            "INVALID_IMAGE_TYPE",
            "image_type chỉ nhận id_card/anh_the hoặc evidence/minh_chung.",
            started,
        )
    if not isinstance(max_output_bytes, int) or max_output_bytes < 1024:
        return _failure("INVALID_LIMIT", "max_output_bytes phải là số nguyên từ 1024 trở lên.", started)

    try:
        validated = validate_image_bytes(image_bytes)
    except ImageValidationError as exc:
        return _failure("INVALID_IMAGE", str(exc), started)

    # EXIF orientation is applied before face detection and geometry changes.
    image = ImageOps.exif_transpose(validated.image).convert("RGB")
    original_width, original_height = image.size
    faces: list[dict[str, Any]] = []
    orientation_correction_degrees = 0

    try:
        detector_path = str(Path(model_path or MODEL_PATH).resolve())
        score_threshold = 0.70 if normalized_type == "id_card" else EVIDENCE_FACE_SCORE_THRESHOLD
        detector = _get_detector(detector_path, score_threshold)
        faces = detector.detect(np.asarray(image))

        if normalized_type == "id_card":
            # Landscape ID-card uploads are often portraits whose pixels were
            # rotated while the EXIF tag was lost. Compare right-angle
            # orientations even when the landscape frame produces a weak
            # false positive; prefer a portrait frame after face-count parity.
            if not faces or image.width > image.height:
                orientation_candidates: list[tuple[int, Image.Image, list[dict[str, Any]]]] = []
                if faces:
                    orientation_candidates.append((0, image, faces))
                for clockwise_degrees in (90, 180, 270):
                    rotated = image.rotate(-clockwise_degrees, expand=True)
                    rotated_faces = detector.detect(np.asarray(rotated))
                    orientation_candidates.append((clockwise_degrees, rotated, rotated_faces))
                viable = [candidate for candidate in orientation_candidates if candidate[2]]
                if viable:
                    orientation_correction_degrees, image, faces = max(
                        viable,
                        key=lambda candidate: (
                            len(candidate[2]),
                            int(candidate[1].height >= candidate[1].width),
                            max(face["confidence"] for face in candidate[2]),
                            sum(face["confidence"] for face in candidate[2]),
                        ),
                    )
    except FaceModelError as exc:
        return _failure(
            "FACE_MODEL_UNAVAILABLE",
            str(exc),
            started,
            original_size_bytes=len(image_bytes),
        )

    if normalized_type == "id_card":
        if len(faces) != 1:
            return _failure(
                "FACE_COUNT_INVALID",
                f"Ảnh thẻ phải có đúng 1 khuôn mặt; hệ thống phát hiện {len(faces)} khuôn mặt.",
                started,
                face_count=len(faces),
                faces=faces,
                original_size_bytes=len(image_bytes),
                orientation_correction_degrees=orientation_correction_degrees,
            )

        image = _face_centered_3x4_crop(image, faces[0]).resize(
            ID_PHOTO_SIZE, Image.Resampling.LANCZOS
        )
    else:
        # An activity/evidence image may contain one or many people, but a
        # person-free illustration, blank image or scenery photo is not valid
        # evidence of a student activity. Use a lower score threshold because
        # participants may be farther from the camera than in an ID portrait.
        if not faces:
            return _failure(
                "FACE_NOT_FOUND",
                "Ảnh minh chứng phải có ít nhất 1 khuôn mặt; hệ thống không phát hiện khuôn mặt nào.",
                started,
                face_count=0,
                faces=[],
                original_size_bytes=len(image_bytes),
            )
        image = _resize_evidence(image)

    try:
        output_bytes, quality, output_size = _encode_under_limit(image, max_output_bytes)
    except ValueError as exc:
        return _failure(
            "COMPRESSION_FAILED",
            str(exc),
            started,
            face_count=len(faces),
            faces=faces,
            original_size_bytes=len(image_bytes),
        )

    output_image = Image.open(BytesIO(output_bytes))
    output_width, output_height = output_image.size
    return {
        "success": True,
        "code": "OK",
        "message": "Chuẩn hóa hình ảnh thành công.",
        "image_bytes": output_bytes,
        "format": "JPEG",
        "width": output_width,
        "height": output_height,
        "size_bytes": output_size,
        "original_size_bytes": len(image_bytes),
        "face_count": len(faces),
        "faces": faces,
        "orientation_correction_degrees": orientation_correction_degrees,
        "image_type": normalized_type,
        "jpeg_quality": quality,
        "processing_ms": round((perf_counter() - started) * 1000, 2),
        "source_format": validated.source_format,
        "source_width": original_width,
        "source_height": original_height,
    }

