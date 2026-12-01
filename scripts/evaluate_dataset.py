"""Evaluate YuNet's exact-one-face decision against manually verified labels."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from image_core import process_image  # noqa: E402


def _true_label(face_count_text: str, filename: str) -> str:
    try:
        face_count = int(face_count_text)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"labels.csv: face_count phải là số nguyên cho ảnh {filename!r}."
        ) from exc
    if face_count < 0:
        raise ValueError(f"labels.csv: face_count không được âm cho ảnh {filename!r}.")
    return "valid" if face_count == 1 else "invalid"


def _metrics(y_true: list[str], y_pred: list[str]) -> dict[str, float | int]:
    tp = sum(t == "valid" and p == "valid" for t, p in zip(y_true, y_pred))
    fp = sum(t == "invalid" and p == "valid" for t, p in zip(y_true, y_pred))
    fn = sum(t == "valid" and p == "invalid" for t, p in zip(y_true, y_pred))
    tn = sum(t == "invalid" and p == "invalid" for t, p in zip(y_true, y_pred))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if precision + recall else 0.0
    return {
        "samples": len(y_true),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def evaluate(labels_path: Path, data_root: Path, split: str, output_path: Path) -> dict:
    if not labels_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy file nhãn: {labels_path}")

    y_true: list[str] = []
    y_pred: list[str] = []
    prediction_rows: list[dict[str, object]] = []

    with labels_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"filename", "image_type", "split", "face_count"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"labels.csv thiếu cột bắt buộc: {', '.join(sorted(missing))}")

        for row in reader:
            if split != "all" and (row.get("split") or "").strip().lower() != split.lower():
                continue
            if (row.get("image_type") or "").strip().lower() not in {
                "id_card", "anh_the", "id", "student_id"
            }:
                continue

            filename = (row.get("filename") or "").strip()
            if not filename:
                raise ValueError("labels.csv có dòng ảnh thẻ nhưng filename đang trống.")
            image_path = Path(filename)
            if not image_path.is_absolute():
                image_path = data_root / image_path
            if not image_path.is_file():
                raise FileNotFoundError(f"Không tìm thấy ảnh được khai báo trong labels.csv: {image_path}")

            actual_label = _true_label(row.get("face_count", ""), filename)
            declared_label = (row.get("label") or "").strip().lower()
            if declared_label and declared_label != actual_label:
                raise ValueError(
                    f"Nhãn label không khớp face_count cho {filename!r}: "
                    f"label={declared_label!r}, mong đợi {actual_label!r}."
                )
            result = process_image(image_path.read_bytes(), "id_card")
            if result["code"] == "FACE_MODEL_UNAVAILABLE":
                raise RuntimeError(result["message"])
            if result["code"] not in {"OK", "FACE_COUNT_INVALID"}:
                raise RuntimeError(f"Không đánh giá được {filename}: {result['message']}")

            predicted_face_count = int(result["face_count"] or 0)
            predicted_label = "valid" if predicted_face_count == 1 else "invalid"
            y_true.append(actual_label)
            y_pred.append(predicted_label)
            prediction_rows.append(
                {
                    "filename": filename,
                    "split": row.get("split", ""),
                    "true_face_count": int(row["face_count"]),
                    "predicted_face_count": predicted_face_count,
                    "true_label": actual_label,
                    "predicted_label": predicted_label,
                    "correct": actual_label == predicted_label,
                    "processing_ms": result.get("processing_ms", ""),
                }
            )

    if not y_true:
        raise ValueError(
            f"Không có ảnh thẻ phù hợp để đánh giá ở split={split!r}. "
            "Hãy thêm ảnh và nhãn đã kiểm tra vào labels.csv."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(prediction_rows[0].keys()))
        writer.writeheader()
        writer.writerows(prediction_rows)
    return _metrics(y_true, y_pred)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", default="test", help="Split cần đánh giá: test (mặc định) hoặc all")
    parser.add_argument("--labels", type=Path, default=PROJECT_ROOT / "data" / "labels.csv")
    parser.add_argument("--data-root", type=Path, default=PROJECT_ROOT / "data" / "samples")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "outputs" / "predictions.csv")
    args = parser.parse_args()

    if args.split.strip().lower() == "demo":
        print(
            "Từ chối tính Precision/Recall/F1 trên split=demo. Ảnh Pexels trong bộ demo "
            "chỉ dùng minh họa luồng xử lý, không phải tập benchmark ML/AI được cấp phép. "
            "Hãy dùng bộ dữ liệu có quyền sử dụng và nhãn chuẩn độc lập cho split=test.",
            file=sys.stderr,
        )
        return 2

    try:
        metrics = evaluate(args.labels, args.data_root, args.split, args.output)
    except Exception as exc:  # CLI boundary: print a useful error and return non-zero.
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1

    print(f"Số ảnh đánh giá: {metrics['samples']}")
    print(f"TP={metrics['tp']} | FP={metrics['fp']} | FN={metrics['fn']} | TN={metrics['tn']}")
    print(f"Precision: {metrics['precision']:.4f} ({metrics['precision'] * 100:.2f}%)")
    print(f"Recall:    {metrics['recall']:.4f} ({metrics['recall'] * 100:.2f}%)")
    print(f"F1-score:  {metrics['f1']:.4f} ({metrics['f1'] * 100:.2f}%)")
    print(f"Đã lưu dự đoán: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

