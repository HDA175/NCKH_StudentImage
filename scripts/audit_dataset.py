"""Audit sample images and human labels before calculating evaluation metrics."""

from __future__ import annotations

import argparse
import csv
import hashlib
from collections import Counter
from pathlib import Path

from PIL import Image, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples"
LABELS = ROOT / "data" / "labels.csv"
EXTENSIONS = {".jpg", ".jpeg", ".png"}
VALID_SPLITS = {"train", "validation", "test", "demo"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-count", type=int, default=20)
    args = parser.parse_args()

    files = sorted(
        (p for p in SAMPLES.rglob("*") if p.is_file() and p.suffix.lower() in EXTENSIONS),
        key=lambda p: p.relative_to(SAMPLES).as_posix().lower(),
    )
    print(f"Image files found: {len(files)} / expected {args.expected_count}")

    labels: dict[str, dict[str, str]] = {}
    errors = False
    if not LABELS.is_file():
        print(f"ERROR: labels.csv not found: {LABELS}")
        return 1
    with LABELS.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"filename", "image_type", "split", "face_count", "label", "notes"}
        missing_columns = required - set(reader.fieldnames or [])
        if missing_columns:
            print("ERROR: missing columns:", ", ".join(sorted(missing_columns)))
            return 1
        for row in reader:
            name = (row.get("filename") or "").strip()
            if name:
                if name in labels:
                    print(f"ERROR: duplicate labels.csv row: {name}")
                    errors = True
                labels[name] = {k: (v or "").strip() for k, v in row.items() if k}

    file_names = {p.relative_to(SAMPLES).as_posix() for p in files}
    label_names = set(labels)
    missing_rows = sorted(file_names - label_names)
    missing_files = sorted(label_names - file_names)
    if missing_rows:
        print(f"ERROR: images without label rows: {len(missing_rows)}")
        for name in missing_rows[:20]:
            print("  -", name)
    if missing_files:
        print(f"ERROR: label rows without image files: {len(missing_files)}")
        for name in missing_files[:20]:
            print("  -", name)

    split_counts: Counter[str] = Counter()
    type_counts: Counter[str] = Counter()
    seen_hashes: dict[str, str] = {}
    errors = errors or bool(missing_rows or missing_files)
    for path in files:
        relative = path.relative_to(SAMPLES).as_posix()
        try:
            with Image.open(path) as image:
                actual_format = (image.format or "").upper()
                image.verify()
            if actual_format not in {"JPEG", "JPG", "PNG"}:
                print(f"ERROR: unsupported actual image format {actual_format}: {relative}")
                errors = True
        except (UnidentifiedImageError, OSError, SyntaxError) as exc:
            print(f"ERROR: invalid image {relative}: {exc}")
            errors = True
            continue

        file_hash = sha256(path)
        if file_hash in seen_hashes:
            print(f"WARNING: exact duplicate image: {relative} == {seen_hashes[file_hash]}")
        else:
            seen_hashes[file_hash] = relative

        row = labels.get(relative)
        if not row:
            continue
        image_type = row.get("image_type", "").lower()
        split = row.get("split", "").lower()
        if image_type not in {"id_card", "evidence"}:
            print(f"ERROR: invalid image_type for {relative}: {image_type!r}")
            errors = True
        if split not in VALID_SPLITS:
            print(f"ERROR: invalid split for {relative}: {split!r}")
            errors = True
        else:
            split_counts[split] += 1
        type_counts[image_type] += 1

        if image_type == "id_card":
            try:
                face_count = int(row.get("face_count", ""))
                if face_count < 0:
                    raise ValueError
            except ValueError:
                print(f"ERROR: missing/invalid manually verified face_count: {relative}")
                errors = True
                continue
            expected_label = "valid" if face_count == 1 else "invalid"
            if row.get("label", "").lower() != expected_label:
                print(
                    f"ERROR: label mismatch for {relative}: expected {expected_label!r} "
                    f"from face_count={face_count}, got {row.get('label')!r}"
                )
                errors = True

    if len(files) != args.expected_count:
        print(f"WARNING: expected {args.expected_count} image files, found {len(files)}.")
    print("Split counts:", dict(split_counts))
    print("Image type counts:", dict(type_counts))
    print("Result:", "FAILED – fix listed errors" if errors else "PASSED – no structural errors")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

