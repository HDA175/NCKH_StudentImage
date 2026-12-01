"""Run the 20-image demo dataset and build visual galleries plus a CSV report."""

from __future__ import annotations

import csv
import json
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from image_core import process_image  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
LABELS = ROOT / "data" / "labels.csv"
SOURCES = SAMPLES / "sources.csv"
OUTPUTS = ROOT / "outputs" / "sample_dataset"


def _font(size: int):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _fit(image: Image.Image, width: int, height: int) -> Image.Image:
    image = image.copy().convert("RGB")
    image.thumbnail((width, height), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (width, height), (236, 240, 245))
    canvas.paste(image, ((width - image.width) // 2, (height - image.height) // 2))
    return canvas


def _fit_with_boxes(
    image: Image.Image,
    faces: list[dict[str, object]],
    width: int,
    height: int,
) -> Image.Image:
    """Fit an image and draw visible YuNet boxes after scaling to gallery size."""
    preview = image.copy().convert("RGB")
    scale = min(width / preview.width, height / preview.height)
    preview_size = (max(1, round(preview.width * scale)), max(1, round(preview.height * scale)))
    preview = preview.resize(preview_size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (width, height), (236, 240, 245))
    offset_x = (width - preview.width) // 2
    offset_y = (height - preview.height) // 2
    canvas.paste(preview, (offset_x, offset_y))
    draw = ImageDraw.Draw(canvas)
    for face in faces:
        x1 = offset_x + int(round(float(face["x"]) * scale))
        y1 = offset_y + int(round(float(face["y"]) * scale))
        x2 = x1 + int(round(float(face["width"]) * scale))
        y2 = y1 + int(round(float(face["height"]) * scale))
        draw.rectangle((x1, y1, x2, y2), outline=(0, 190, 80), width=4)
        draw.text((x1, max(0, y1 - 19)), f"YuNet {float(face['confidence']):.2f}", fill=(0, 140, 60), font=_font(14))
    return canvas


def _safe_float(value):
    return round(float(value), 2) if value is not None else ""


def main() -> int:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    processed_dir = OUTPUTS / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    with LABELS.open("r", encoding="utf-8-sig", newline="") as handle:
        label_rows = list(csv.DictReader(handle))
    with SOURCES.open("r", encoding="utf-8-sig", newline="") as handle:
        source_rows = {r["filename"]: r for r in csv.DictReader(handle)}

    rows: list[dict[str, object]] = []
    panels: list[Image.Image] = []
    panel_width, image_width, image_height = 1500, 700, 270
    header_height, footer_height = 54, 82

    for index, label in enumerate(label_rows, start=1):
        filename = label["filename"].strip()
        image_type = label["image_type"].strip()
        source_path = SAMPLES / filename
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
        source_bytes = source_path.read_bytes()
        result = process_image(source_bytes, image_type)
        source_info = source_rows.get(filename, {})

        original = Image.open(BytesIO(source_bytes))
        original = ImageOps.exif_transpose(original).convert("RGB")
        original_width, original_height = original.size
        orientation = int(result.get("orientation_correction_degrees", 0) or 0)
        if image_type == "id_card" and orientation:
            original = original.rotate(-orientation, expand=True)

        output_path = processed_dir / f"{Path(filename).stem}_standardized.jpg"
        if result["success"]:
            output_bytes = result["image_bytes"]
            output_path.write_bytes(output_bytes)
            output_image = Image.open(BytesIO(output_bytes)).convert("RGB")
        else:
            output_bytes = None
            output_image = Image.new("RGB", (600, 800), (255, 239, 239))
            out_draw = ImageDraw.Draw(output_image)
            out_draw.text((38, 330), "IMAGE REJECTED", fill=(180, 35, 24), font=_font(30))
            out_draw.text((38, 390), result["code"], fill=(180, 35, 24), font=_font(21))

        true_count_text = label.get("face_count", "")
        true_count = int(true_count_text) if true_count_text else None
        predicted_count = result.get("face_count")
        reduction = None
        if result.get("size_bytes"):
            reduction = (1 - result["size_bytes"] / len(source_bytes)) * 100

        rows.append(
            {
                "filename": filename,
                "image_type": image_type,
                "split": label["split"],
                "manually_observed_face_count_for_demo": true_count if true_count is not None else "",
                "predicted_face_count": predicted_count if predicted_count is not None else "",
                "success": result["success"],
                "code": result["code"],
                "orientation_correction_degrees": orientation,
                "source_width": original_width,
                "source_height": original_height,
                "source_bytes": len(source_bytes),
                "output_width": result.get("width") or "",
                "output_height": result.get("height") or "",
                "output_bytes": result.get("size_bytes") or "",
                "size_reduction_percent": _safe_float(reduction),
                "processing_ms": result.get("processing_ms"),
                "photographer": source_info.get("photographer", ""),
                "source_page_url": source_info.get("source_page_url", ""),
                "license": source_info.get("license", ""),
                "output_path": str(output_path.relative_to(ROOT)) if result["success"] else "",
            }
        )

        panel_height = header_height + image_height + footer_height
        panel = Image.new("RGB", (panel_width, panel_height), "white")
        pd = ImageDraw.Draw(panel)
        title = f"{index:02d}. {filename}   |   {image_type.upper()}   |   {'OK' if result['success'] else 'REJECTED'}"
        pd.text((18, 14), title, fill=(25, 42, 65), font=_font(22))
        input_thumb = _fit_with_boxes(original, result.get("faces", []), image_width, image_height)
        output_thumb = _fit(output_image, image_width, image_height)
        panel.paste(input_thumb, (18, header_height))
        panel.paste(output_thumb, (panel_width - image_width - 18, header_height))
        pd.text((30, header_height + 8), "INPUT / YUNET BOX", fill=(20, 35, 55), font=_font(18))
        pd.text((panel_width - image_width + 5, header_height + 8), "OUTPUT", fill=(20, 35, 55), font=_font(18))

        if image_type == "id_card":
            quality_line = (
                f"Manual visual count for demo: {true_count} face(s)  |  "
                f"YuNet detected: {predicted_count}"
            )
        else:
            quality_line = "Evidence branch: face detection not required"
        size_line = (
            f"Bytes: {len(source_bytes):,} -> {result.get('size_bytes') or '-'}  |  "
            f"Size change: {f'{reduction:.1f}%' if reduction is not None else '-'}  |  "
            f"Time: {result.get('processing_ms')} ms"
        )
        attribution_line = f"Source: {source_info.get('photographer', '')} | Pexels Free License"
        pd.text((18, header_height + image_height + 8), quality_line, fill=(35, 45, 60), font=_font(17))
        pd.text((18, header_height + image_height + 31), size_line, fill=(35, 45, 60), font=_font(16))
        pd.text((18, header_height + image_height + 54), attribution_line, fill=(80, 90, 105), font=_font(14))
        panels.append(panel)

        json_result = {k: v for k, v in result.items() if k != "image_bytes"}
        (processed_dir / f"{Path(filename).stem}_result.json").write_text(
            json.dumps(json_result, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    summary_path = OUTPUTS / "sample_dataset_summary.csv"
    with summary_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    per_page = 4
    for page_index in range((len(panels) + per_page - 1) // per_page):
        page_panels = panels[page_index * per_page : (page_index + 1) * per_page]
        page = Image.new("RGB", (panel_width, sum(p.height for p in page_panels)), (228, 234, 241))
        y = 0
        for panel in page_panels:
            page.paste(panel, (0, y))
            y += panel.height
        page.save(OUTPUTS / f"sample_dataset_gallery_{page_index + 1:02d}.jpg", format="JPEG", quality=88, optimize=True)

    print(f"Samples processed: {len(rows)}")
    print(f"Summary CSV: {summary_path}")
    print(f"Gallery pages: {len(panels[::per_page]) if panels else 0}")
    print(f"Output directory: {OUTPUTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

