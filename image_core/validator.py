"""Input validation based on the actual file contents, not its filename."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from .config import MAX_IMAGE_PIXELS, MAX_INPUT_BYTES


class ImageValidationError(ValueError):
    """Raised when an uploaded file is not an acceptable image."""


@dataclass(frozen=True)
class ValidatedImage:
    image: Image.Image
    source_format: str
    width: int
    height: int


def validate_image_bytes(image_bytes: bytes) -> ValidatedImage:
    """Verify that bytes contain a readable JPG/JPEG or PNG image."""
    if not isinstance(image_bytes, (bytes, bytearray)):
        raise ImageValidationError("Dữ liệu đầu vào phải là bytes.")
    if not image_bytes:
        raise ImageValidationError("Tệp ảnh đang rỗng.")
    if len(image_bytes) > MAX_INPUT_BYTES:
        raise ImageValidationError("Ảnh đầu vào vượt quá giới hạn 20 MB.")

    try:
        with Image.open(BytesIO(image_bytes)) as probe:
            actual_format = (probe.format or "").upper()
            if actual_format not in {"JPEG", "JPG", "PNG"}:
                raise ImageValidationError(
                    f"Định dạng thực tế là {actual_format or 'không xác định'}; chỉ hỗ trợ JPG/JPEG/PNG."
                )
            width, height = probe.size
            if width <= 0 or height <= 0:
                raise ImageValidationError("Kích thước ảnh không hợp lệ.")
            if width * height > MAX_IMAGE_PIXELS:
                raise ImageValidationError("Ảnh có số điểm ảnh vượt quá giới hạn an toàn.")
            probe.verify()

        # Re-open after verify() because Pillow invalidates the first decoder.
        with Image.open(BytesIO(image_bytes)) as decoded:
            decoded.load()
            normalized = decoded.copy()
            return ValidatedImage(
                image=normalized,
                source_format=actual_format,
                width=width,
                height=height,
            )
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ImageValidationError("Tệp không phải ảnh hợp lệ hoặc ảnh bị lỗi.") from exc

