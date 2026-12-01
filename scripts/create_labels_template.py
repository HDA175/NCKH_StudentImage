"""Create or refresh blank annotation rows for images in data/samples/.

This script never invents face_count or labels. Existing non-empty annotations
are preserved for files that are still present.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples"
LABELS = ROOT / "data" / "labels.csv"
FIELDS = ["filename", "image_type", "split", "face_count", "label", "notes"]
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image-type", choices=("id_card", "evidence"), default="id_card")
    args = parser.parse_args()

    existing: dict[str, dict[str, str]] = {}
    if LABELS.is_file():
        with LABELS.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("filename"):
                    existing[row["filename"]] = {field: row.get(field, "") or "" for field in FIELDS}

    files = sorted(
        (path for path in SAMPLES.rglob("*") if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS),
        key=lambda path: path.as_posix().lower(),
    )
    rows: list[dict[str, str]] = []
    for path in files:
        relative = path.relative_to(SAMPLES).as_posix()
        row = existing.get(relative, {field: "" for field in FIELDS})
        row["filename"] = relative
        row["image_type"] = row["image_type"] or args.image_type
        row["split"] = row["split"] or "train"
        rows.append(row)

    LABELS.parent.mkdir(parents=True, exist_ok=True)
    with LABELS.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Images found: {len(files)}")
    print(f"Label template: {LABELS}")
    print("face_count and label were left blank for manual annotation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

