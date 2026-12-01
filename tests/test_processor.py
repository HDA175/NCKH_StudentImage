from io import BytesIO

from PIL import Image

from image_core.processor import process_image
from image_core.config import MODEL_PATH
from image_core.face_detector import YuNetFaceDetector
from image_core.validator import ImageValidationError, validate_image_bytes
import numpy as np


def make_image(image_format: str = "JPEG", size: tuple[int, int] = (1600, 1200)) -> bytes:
    image = Image.new("RGB", size, (120, 160, 200))
    buffer = BytesIO()
    image.save(buffer, format=image_format)
    return buffer.getvalue()


def test_validator_accepts_jpeg_and_png():
    assert validate_image_bytes(make_image("JPEG")).source_format == "JPEG"
    assert validate_image_bytes(make_image("PNG")).source_format == "PNG"


def test_validator_rejects_fake_image_bytes():
    try:
        validate_image_bytes(b"not-an-image")
    except ImageValidationError:
        pass
    else:
        raise AssertionError("Expected invalid image bytes to be rejected")


def test_evidence_image_is_resized_and_jpeg_encoded():
    result = process_image(make_image(), "evidence")
    assert result["success"] is True
    assert result["format"] == "JPEG"
    assert max(result["width"], result["height"]) <= 1280
    assert result["size_bytes"] < 200_000
    assert result["image_bytes"].startswith(b"\xff\xd8")


def test_exif_orientation_is_applied_before_processing():
    image = Image.new("RGB", (300, 600), (10, 30, 50))
    exif = Image.Exif()
    exif[274] = 6  # Rotate 90 degrees clockwise when displayed.
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    result = process_image(buffer.getvalue(), "evidence")
    assert result["success"] is True
    assert (result["source_width"], result["source_height"]) == (600, 300)


def test_unknown_image_type_returns_structured_error():
    result = process_image(make_image(), "unknown")
    assert result["success"] is False
    assert result["code"] == "INVALID_IMAGE_TYPE"


def test_yunet_model_loads_and_runs_on_blank_image():
    if not MODEL_PATH.is_file():
        raise AssertionError("YuNet model file is missing")
    detector = YuNetFaceDetector()
    faces = detector.detect(np.zeros((480, 640, 3), dtype=np.uint8))
    assert isinstance(faces, list)


def test_id_card_without_face_is_rejected_by_yunet():
    result = process_image(make_image(), "id_card")
    assert result["success"] is False
    assert result["code"] == "FACE_COUNT_INVALID"
    assert result["face_count"] == 0


def test_id_card_with_pixels_rotated_but_no_exif_is_auto_corrected():
    # This demo photo is physically sideways and does not rely on EXIF metadata.
    image_path = MODEL_PATH.parents[1] / "data" / "demo" / "demo2.jpg"
    if not image_path.is_file():
        raise AssertionError(f"Missing rotated demo fixture: {image_path}")
    result = process_image(image_path.read_bytes(), "id_card")
    assert result["success"] is True
    assert result["face_count"] == 1
    assert result["orientation_correction_degrees"] in {90, 180, 270}
    assert (result["width"], result["height"]) == (600, 800)


def test_synthetic_no_face_demo_is_rejected():
    image_path = MODEL_PATH.parents[1] / "data" / "demo" / "no_face_synthetic.png"
    if not image_path.is_file():
        raise AssertionError(f"Missing synthetic negative fixture: {image_path}")
    result = process_image(image_path.read_bytes(), "id_card")
    assert result["success"] is False
    assert result["code"] == "FACE_COUNT_INVALID"
    assert result["face_count"] == 0

