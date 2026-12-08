from io import BytesIO

from PIL import Image

from image_core.processor import process_image
import image_core.processor as processor_module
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
    image_path = MODEL_PATH.parents[1] / "data" / "samples" / "evidence_01.jpg"
    result = process_image(image_path.read_bytes(), "evidence")
    assert result["success"] is True
    assert result["format"] == "JPEG"
    assert max(result["width"], result["height"]) <= 1280
    assert result["size_bytes"] < 200_000
    assert result["image_bytes"].startswith(b"\xff\xd8")
    assert result["face_count"] >= 1


def test_evidence_without_a_detected_person_is_rejected():
    image_path = MODEL_PATH.parents[1] / "data" / "demo" / "no_face_synthetic.png"
    result = process_image(image_path.read_bytes(), "evidence")
    assert result["success"] is False
    assert result["code"] == "FACE_NOT_FOUND"
    assert result["face_count"] == 0
    assert result["image_bytes"] is None


def test_distant_faces_in_evidence_are_detected_with_evidence_threshold():
    # This sample's faces are small/distant: the ID-card threshold (0.70)
    # misses them, while the evidence-specific threshold (0.50) detects them.
    image_path = MODEL_PATH.parents[1] / "data" / "samples" / "evidence_03.jpg"
    result = process_image(image_path.read_bytes(), "evidence")
    assert result["success"] is True
    assert result["face_count"] >= 1


def test_exif_orientation_is_applied_before_processing():
    image_path = MODEL_PATH.parents[1] / "data" / "samples" / "idcard_02.jpg"
    with Image.open(image_path) as source:
        image = source.convert("RGB")
    original_size = image.size
    exif = Image.Exif()
    exif[274] = 6  # Rotate 90 degrees clockwise when displayed.
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    result = process_image(buffer.getvalue(), "evidence")
    assert result["success"] is True
    assert (result["source_width"], result["source_height"]) == (original_size[1], original_size[0])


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


def test_id_card_with_pixels_rotated_but_no_exif_is_auto_corrected(monkeypatch):
    # Use a fake detector so this unit test is independent of stock-photo files.
    class OrientationAwareFakeDetector:
        def detect(self, image_rgb):
            height, width = image_rgb.shape[:2]
            if height <= width:
                return []
            return [{"x": 300, "y": 350, "width": 300, "height": 400, "confidence": 0.99}]

    monkeypatch.setattr(processor_module, "_get_detector", lambda *_args: OrientationAwareFakeDetector())
    result = process_image(make_image("JPEG", size=(1600, 1200)), "id_card")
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


def test_yunet_rescales_boxes_back_to_original_coordinates():
    detector = YuNetFaceDetector()

    class FakeDetector:
        def __init__(self):
            self.input_size = None

        def setInputSize(self, size):
            self.input_size = size

        def detect(self, image):
            assert image.shape[1] == 1280
            assert image.shape[0] == 1920
            detection = np.array([[10, 20, 30, 40, 0, 0, 0, 0, 0, 0, 0, 0.91]], dtype=np.float32)
            return 1, detection

    detector.detector = FakeDetector()
    faces = detector.detect(np.zeros((3840, 2560, 3), dtype=np.uint8))
    assert faces == [
        {"x": 20, "y": 40, "width": 60, "height": 80, "confidence": float(np.float32(0.91))}
    ]

