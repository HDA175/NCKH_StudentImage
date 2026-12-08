"""Shared configuration for the image-processing pipeline."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = PROJECT_ROOT / "models" / "face_detection_yunet_2023mar.onnx"

# The assignment requires the output image to be strictly smaller than 200 KB.
MAX_OUTPUT_BYTES = 200_000
MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000

# Student ID photos use a portrait 3:4 crop; evidence images keep their ratio
# and are limited to 1280 pixels on their longest edge after face validation.
ID_PHOTO_SIZE = (600, 800)
EVIDENCE_MAX_EDGE = 1280
# Limit YuNet's input size for predictable latency on high-resolution stock photos.
FACE_DETECTION_MAX_EDGE = 1920
# Evidence photos may contain smaller/distant faces than student ID portraits.
# Use a slightly lower YuNet confidence threshold for the "at least one person"
# check, while ID-card validation keeps the stricter 0.70 threshold.
EVIDENCE_FACE_SCORE_THRESHOLD = 0.50
JPEG_FORMAT = "JPEG"

