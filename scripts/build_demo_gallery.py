"""Build a visual side-by-side gallery and CSV summary from demo_manifest.csv."""

from __future__ import annotations

import csv
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from image_core import process_image  # noqa: E402


DEMO_DIR = PROJECT_ROOT / "data" / "demo"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
MANIFEST = DEMO_DIR / "demo_manifest.csv"


def _font(size: int = 20):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _fit(image: Image.Image, width: int, height: int) -> Image.Image:
    preview = image.copy()
    preview.thumbnail((width, height), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (width, height), "#e9edf2")
    x = (width - preview.width) // 2
    y = (height - preview.height) // 2
    canvas.paste(preview.convert("RGB"), (x, y))
    return canvas


def _fit_with_boxes(image: Image.Image, faces: list[dict[str, object]], width: int, height: int) -> Image.Image:
    preview = image.copy().convert("RGB")
    scale = min(width / preview.width, height / preview.height)
    preview = preview.resize((max(1, round(preview.width * scale)), max(1, round(preview.height * scale))), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (width, height), "#e9edf2")
    offset_x, offset_y = (width - preview.width) // 2, (height - preview.height) // 2
    canvas.paste(preview, (offset_x, offset_y))
    draw = ImageDraw.Draw(canvas)
    for face in faces:
        x1 = offset_x + int(round(float(face["x"]) * scale))
        y1 = offset_y + int(round(float(face["y"]) * scale))
        x2 = x1 + int(round(float(face["width"]) * scale))
        y2 = y1 + int(round(float(face["height"]) * scale))
        draw.rectangle((x1, y1, x2, y2), outline="#00be50", width=4)
        draw.text((x1, max(0, y1 - 18)), f"YuNet {float(face['confidence']):.2f}", fill="#008c3c", font=_font(14))
    return canvas


def main() -> int:
    if not MANIFEST.is_file():
        raise FileNotFoundError(f"Thiếu manifest: {MANIFEST}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    panel_width, panel_height, header_height, footer_height = 520, 620, 100, 120
    rows: list[dict[str, object]] = []
    panels: list[Image.Image] = []

    with MANIFEST.open("r", encoding="utf-8-sig", newline="") as handle:
        manifest_rows = list(csv.DictReader(handle))

    for entry in manifest_rows:
        if entry.get("include_in_gallery", "true").strip().lower() != "true":
            continue
        filename = entry["filename"].strip()
        image_type = entry["image_type"].strip()
        input_path = DEMO_DIR / filename
        if not input_path.is_file():
            rows.append({"filename": filename, "status": "MISSING", "message": str(input_path)})
            continue

        input_bytes = input_path.read_bytes()
        result = process_image(input_bytes, image_type)
        original = Image.open(BytesIO(input_bytes))
        original = ImageOps.exif_transpose(original).convert("RGB")

        orientation = int(result.get("orientation_correction_degrees", 0) or 0)
        if image_type == "id_card" and orientation:
            original = original.rotate(-orientation, expand=True)
        if result["success"]:
            output = Image.open(BytesIO(result["image_bytes"])).convert("RGB")
            (OUTPUT_DIR / f"{input_path.stem}_standardized.jpg").write_bytes(result["image_bytes"])
        else:
            output = Image.new("RGB", (600, 800), "#fff0f0")
            failure_draw = ImageDraw.Draw(output)
            failure_draw.text((35, 330), "IMAGE REJECTED", fill="#b42318", font=_font(28))
            failure_draw.text((35, 380), result["code"], fill="#b42318", font=_font(20))

        source_preview = _fit_with_boxes(original, result.get("faces", []), panel_width, panel_height)
        output_preview = _fit(output, panel_width, panel_height)
        reduction = None
        if result.get("size_bytes") and result.get("original_size_bytes"):
            reduction = (1 - result["size_bytes"] / result["original_size_bytes"]) * 100

        if reduction is None:
            size_change_label = "Size change: -"
        elif reduction >= 0:
            size_change_label = f"Size reduction: {reduction:.1f}%"
        else:
            size_change_label = f"Size increase: {abs(reduction):.1f}%"
        info = (
            f"Type: {image_type} | Status: {'OK' if result['success'] else 'REJECTED'}\n"
            f"Input: {original.width}x{original.height} | Output: "
            f"{result.get('width') or '-'}x{result.get('height') or '-'}\n"
            f"Faces: {result.get('face_count') if result.get('face_count') is not None else 'not checked'} | "
            f"Rotate: {orientation}° | Time: {result.get('processing_ms')} ms\n"
            f"Bytes: {result.get('original_size_bytes')} -> {result.get('size_bytes') or '-'} | "
            f"{size_change_label}"
        )
        rows.append(
            {
                "filename": filename,
                "image_type": image_type,
                "scenario": entry.get("scenario", ""),
                "success": result["success"],
                "code": result["code"],
                "face_count": result.get("face_count"),
                "orientation_correction_degrees": orientation,
                "original_width": original.width,
                "original_height": original.height,
                "original_size_bytes": result.get("original_size_bytes"),
                "output_width": result.get("width"),
                "output_height": result.get("height"),
                "output_size_bytes": result.get("size_bytes"),
                "reduction_percent": round(reduction, 2) if reduction is not None else None,
                "processing_ms": result.get("processing_ms"),
                "synthetic": entry.get("synthetic", "false"),
            }
        )

        panel = Image.new("RGB", (panel_width * 2, header_height + panel_height + footer_height), "white")
        panel_draw = ImageDraw.Draw(panel)
        panel_draw.text((18, 18), f"{filename} — {entry.get('description', '')}", fill="#14213d", font=_font(20))
        panel.paste(source_preview, (0, header_height))
        panel.paste(output_preview, (panel_width, header_height))
        panel_draw.text((18, 68), "INPUT / DETECTION", fill="#14213d", font=_font(20))
        panel_draw.text((panel_width + 18, 68), "STANDARDIZED OUTPUT", fill="#14213d", font=_font(20))
        panel_draw.multiline_text((18, header_height + panel_height + 12), info, fill="#202939", font=_font(16), spacing=6)
        panels.append(panel)

    if panels:
        gallery = Image.new("RGB", (panels[0].width, sum(p.height for p in panels)), "#dce2ea")
        y = 0
        for panel in panels:
            gallery.paste(panel, (0, y))
            y += panel.height
        gallery.save(OUTPUT_DIR / "demo_gallery.jpg", format="JPEG", quality=88, optimize=True)

    if rows:
        with (OUTPUT_DIR / "demo_summary.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    print(f"Included demos: {len(panels)}")
    print(f"Gallery: {OUTPUT_DIR / 'demo_gallery.jpg'}")
    print(f"Summary: {OUTPUT_DIR / 'demo_summary.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

