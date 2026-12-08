"""Run a repeatable local pilot of the image-processing pipeline.

This is NOT an AWS Lambda or container benchmark. It measures the existing
process_image() implementation on the current Windows machine, using warm
worker processes and concurrency levels 1, 2 and 4. The report explicitly
labels these results as a local pilot so they cannot be mistaken for cloud
architecture measurements.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = ROOT / "data" / "samples"
LABELS_FILE = ROOT / "data" / "labels.csv"
REPORTS_DIR = ROOT / "reports_and_charts"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from image_core import process_image


def percentile(values: list[float], p: float) -> float:
    """Linear-interpolated percentile (same convention as Excel PERCENTILE.INC)."""
    if not values:
        return float("nan")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * p
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def load_samples() -> list[dict[str, str]]:
    with LABELS_FILE.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    samples = [
        row for row in rows
        if row.get("split", "").strip().lower() == "demo"
        and row.get("filename")
        and (SAMPLES_DIR / row["filename"]).is_file()
    ]
    if not samples:
        raise RuntimeError("Không tìm thấy ảnh split=demo trong data/samples.")
    return samples


def _process_one(job: tuple[str, str, int, int]) -> dict[str, Any]:
    filename, image_type, repeat_no, concurrency = job
    path = SAMPLES_DIR / filename
    started = perf_counter()
    raw_bytes = path.read_bytes()
    result = process_image(raw_bytes, image_type=image_type)
    worker_elapsed_ms = (perf_counter() - started) * 1000
    return {
        "filename": filename,
        "image_type": image_type,
        "repeat_no": repeat_no,
        "concurrency": concurrency,
        "pid": os.getpid(),
        "success": bool(result.get("success")),
        "code": result.get("code", ""),
        "processing_ms": float(result.get("processing_ms") or 0),
        "worker_elapsed_ms": round(worker_elapsed_ms, 3),
        "input_size_bytes": len(raw_bytes),
        "output_size_bytes": int(result.get("size_bytes") or 0),
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    fieldnames = list(dict.fromkeys(key for row in rows for key in row.keys()))
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run_pilot(repeats: int, levels: list[int]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    samples = load_samples()
    raw_rows: list[dict[str, Any]] = []
    batch_rows: list[dict[str, Any]] = []
    sample_by_name = {row["filename"]: row for row in samples}

    for concurrency in levels:
        batch_wall_ms_total = 0.0
        with ProcessPoolExecutor(max_workers=concurrency) as pool:
            # Warm each worker with an ID-card sample so ONNX model load is not
            # mixed into the measured warm-worker pilot.
            warm_sample = next((row for row in samples if row["image_type"] == "id_card"), samples[0])
            warm_jobs = [
                pool.submit(_process_one, (warm_sample["filename"], warm_sample["image_type"], 0, concurrency))
                for _ in range(concurrency)
            ]
            for future in as_completed(warm_jobs):
                future.result()

            for repeat_no in range(1, repeats + 1):
                jobs = [
                    (row["filename"], row["image_type"], repeat_no, concurrency)
                    for row in samples
                ]
                started = perf_counter()
                futures = [pool.submit(_process_one, job) for job in jobs]
                batch_results = [future.result() for future in as_completed(futures)]
                batch_wall_ms = (perf_counter() - started) * 1000
                batch_wall_ms_total += batch_wall_ms
                batch_rows.append({
                    "concurrency": concurrency,
                    "repeat_no": repeat_no,
                    "image_count": len(batch_results),
                    "batch_wall_ms": round(batch_wall_ms, 3),
                    "throughput_images_per_sec": round(len(batch_results) / (batch_wall_ms / 1000), 4)
                    if batch_wall_ms > 0 else 0,
                    "worker_pids": ";".join(str(pid) for pid in sorted({r["pid"] for r in batch_results})),
                })
                raw_rows.extend(batch_results)

        # Add total pilot throughput to the final repeat row for each level.
        level_rows = [r for r in batch_rows if r["concurrency"] == concurrency]
        total_images = len(samples) * repeats
        aggregate_throughput = total_images / (batch_wall_ms_total / 1000) if batch_wall_ms_total else 0
        level_rows[-1]["aggregate_throughput_images_per_sec"] = round(aggregate_throughput, 4)

    summary_rows: list[dict[str, Any]] = []
    for concurrency in levels:
        rows = [r for r in raw_rows if r["concurrency"] == concurrency]
        for image_type in ("all", "id_card", "evidence"):
            selected = rows if image_type == "all" else [r for r in rows if r["image_type"] == image_type]
            times = [float(r["processing_ms"]) for r in selected]
            if not times:
                continue
            success_count = sum(1 for r in selected if r["success"])
            summary_rows.append({
                "scope": "local_warm_process_pilot",
                "concurrency": concurrency,
                "image_type": image_type,
                "sample_count": len(selected),
                "success_count": success_count,
                "success_rate_percent": round(success_count / len(selected) * 100, 2),
                "mean_ms": round(mean(times), 3),
                "median_ms": round(median(times), 3),
                "p95_ms": round(percentile(times, 0.95), 3),
                "p99_ms": round(percentile(times, 0.99), 3),
                "throughput_images_per_sec": "" if image_type != "all" else next(
                    (r.get("aggregate_throughput_images_per_sec", "") for r in batch_rows
                     if r["concurrency"] == concurrency and "aggregate_throughput_images_per_sec" in r), ""
                ),
                "latency_metric": "process_image.processing_ms",
                "caveat": "Local Windows process-pool pilot; not AWS Lambda or ECS/Fargate benchmark",
            })

    return raw_rows, batch_rows, summary_rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3, help="Số vòng lặp trên toàn bộ ảnh (mặc định: 3).")
    parser.add_argument("--levels", type=int, nargs="+", default=[1, 2, 4], help="Số worker đồng thời.")
    args = parser.parse_args()
    if args.repeats < 1 or any(level < 1 for level in args.levels):
        parser.error("repeats và mọi concurrency level phải >= 1.")

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    raw_rows, batch_rows, summary_rows = run_pilot(args.repeats, args.levels)
    _write_csv(REPORTS_DIR / "local_pipeline_pilot_raw.csv", raw_rows)
    _write_csv(REPORTS_DIR / "local_pipeline_pilot_batches.csv", batch_rows)
    _write_csv(REPORTS_DIR / "local_pipeline_pilot_summary.csv", summary_rows)

    print(f"Samples: {len(load_samples())}; repeats: {args.repeats}; levels: {args.levels}")
    for row in summary_rows:
        if row["image_type"] == "all":
            print(
                f"workers={row['concurrency']} n={row['sample_count']} "
                f"mean={row['mean_ms']}ms median={row['median_ms']}ms "
                f"p95={row['p95_ms']}ms p99={row['p99_ms']}ms "
                f"throughput={row['throughput_images_per_sec']} img/s"
            )
    print(f"Wrote reports to: {REPORTS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
