"""Run the image pipeline on one local image, without Streamlit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from image_core import process_image  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Đường dẫn ảnh JPG/JPEG/PNG")
    parser.add_argument(
        "--type", required=True, choices=("id_card", "evidence"), help="Loại ảnh cần chuẩn hóa"
    )
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "outputs")
    args = parser.parse_args()

    if not args.input.is_file():
        print(f"Không tìm thấy ảnh: {args.input}", file=sys.stderr)
        return 2

    result = process_image(args.input.read_bytes(), args.type)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary = {key: value for key, value in result.items() if key not in {"image_bytes", "faces"}}
    summary["faces"] = result.get("faces", [])
    summary_path = args.output_dir / f"{args.input.stem}_result.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    if not result["success"]:
        print(f"THẤT BẠI [{result['code']}]: {result['message']}")
        print(f"Chi tiết: {summary_path}")
        return 1

    image_path = args.output_dir / f"{args.input.stem}_standardized.jpg"
    image_path.write_bytes(result["image_bytes"])
    print("XỬ LÝ THÀNH CÔNG")
    print(f"Ảnh đầu ra: {image_path}")
    print(f"Kích thước: {result['width']} x {result['height']} px")
    print(f"Dung lượng: {result['size_bytes']} bytes")
    print(f"Số khuôn mặt: {result['face_count']}")
    print(f"Hiệu chỉnh hướng bổ sung: {result.get('orientation_correction_degrees', 0)} độ")
    print(f"Thời gian xử lý: {result['processing_ms']} ms")
    print(f"Thông tin kết quả: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

