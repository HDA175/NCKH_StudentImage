"""Batch-specific analytics and PNG charts for the Streamlit upload workflow."""

from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import mean, median
from typing import Any

import matplotlib.pyplot as plt


AWS_PRICES = {
    "lambda_memory_gb": 1.0,
    "lambda_gb_second_usd": 0.00001667,
    "lambda_request_per_million_usd": 0.20,
    "fargate_vcpu": 0.25,
    "fargate_memory_gb": 0.5,
    "fargate_vcpu_hour_usd": 0.05056,
    "fargate_gb_hour_usd": 0.00553,
    "s3_standard_gb_month_usd": 0.025,
    "s3_put_per_1000_usd": 0.005,
    "target_images": 1000,
}


def infer_batch_image_type(filename: str) -> str | None:
    """Infer known project/sample prefixes; return None for an unknown name."""
    stem = Path(filename).stem.lower().replace("-", "_")
    if stem.startswith(("idcard", "id_card", "student_id", "no_face")):
        return "id_card"
    if stem.startswith(("evidence", "minhchung", "minh_chung")):
        return "evidence"
    return None


def batch_fingerprint(items: list[tuple[str, bytes, str]]) -> str:
    """Identify the exact ordered selection so stale charts are never reused."""
    digest = sha256()
    for filename, payload, image_type in items:
        digest.update(filename.encode("utf-8", errors="replace"))
        digest.update(b"\0")
        digest.update(image_type.encode("ascii", errors="ignore"))
        digest.update(b"\0")
        digest.update(len(payload).to_bytes(8, "big"))
        digest.update(payload)
    return digest.hexdigest()


def _percentile(values: list[float], percentile_value: float) -> float | None:
    """Inclusive linear percentile, matching Excel PERCENTILE.INC."""
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * percentile_value
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def calculate_batch_metrics(
    rows: list[dict[str, Any]], batch_wall_ms: float
) -> dict[str, Any]:
    """Calculate statistics and an AWS cost scenario from the current upload batch."""
    processing_values = [
        float(row["processing_ms"])
        for row in rows
        if row.get("processing_ms") is not None
    ]
    success_rows = [row for row in rows if row.get("success") is True]
    rejected_count = sum(1 for row in rows if row.get("status") == "REJECTED")
    api_error_count = sum(1 for row in rows if row.get("status") == "API_ERROR")
    image_count = len(rows)
    processed_rows = [
        row for row in rows if row.get("status") in {"COMPLETED", "REJECTED"}
    ]

    latency = {
        "mean_ms": mean(processing_values) if processing_values else None,
        "median_ms": median(processing_values) if processing_values else None,
        "p95_ms": _percentile(processing_values, 0.95),
        "p99_ms": _percentile(processing_values, 0.99),
        "count": len(processing_values),
    }

    total_seconds = max(batch_wall_ms / 1000.0, 1e-9)
    throughput: dict[str, float] = {
        "Toàn bộ lô": len(processed_rows) / total_seconds,
    }
    for image_type, label in (("id_card", "Ảnh thẻ"), ("evidence", "Ảnh minh chứng")):
        typed_rows = [
            row for row in processed_rows if row.get("image_type") == image_type
        ]
        typed_seconds = sum(
            max(float(row.get("request_elapsed_ms") or 0), 0.0) / 1000.0
            for row in typed_rows
        )
        if typed_rows and typed_seconds > 0:
            throughput[label] = len(typed_rows) / typed_seconds

    target_images = int(AWS_PRICES["target_images"])
    avg_processing_ms = mean(processing_values) if processing_values else 0.0
    request_values = [
        float(row.get("request_elapsed_ms") or 0)
        for row in processed_rows
        if row.get("request_elapsed_ms") is not None
    ]
    avg_request_ms = mean(request_values) if request_values else 0.0
    input_sizes = [
        float(row.get("input_size_bytes") or 0)
        for row in processed_rows
        if row.get("input_size_bytes") is not None
    ]
    successful_output_sizes = [
        float(row.get("output_size_bytes") or 0)
        for row in success_rows
        if row.get("output_size_bytes") is not None
    ]
    success_rate = len(success_rows) / len(processed_rows) if processed_rows else 0.0
    avg_input_bytes = mean(input_sizes) if input_sizes else 0.0
    avg_output_bytes = mean(successful_output_sizes) if successful_output_sizes else 0.0

    projected_raw_gb = target_images * avg_input_bytes / 1_000_000_000
    projected_output_gb = target_images * success_rate * avg_output_bytes / 1_000_000_000
    s3_storage_cost = (
        (projected_raw_gb + projected_output_gb)
        * AWS_PRICES["s3_standard_gb_month_usd"]
    )
    s3_input_put_cost = target_images * AWS_PRICES["s3_put_per_1000_usd"] / 1000
    s3_output_put_cost = (
        target_images * success_rate * AWS_PRICES["s3_put_per_1000_usd"] / 1000
    )
    s3_total = s3_storage_cost + s3_input_put_cost + s3_output_put_cost

    # Lambda duration uses the processor's own measured processing_ms.
    lambda_compute_cost = (
        target_images
        * avg_processing_ms / 1000
        * AWS_PRICES["lambda_memory_gb"]
        * AWS_PRICES["lambda_gb_second_usd"]
    )
    lambda_request_cost = (
        target_images * AWS_PRICES["lambda_request_per_million_usd"] / 1_000_000
    )

    # Container scenario assumes one Fargate task runs only while this batch is
    # processed. Client-observed request time is a local proxy, not AWS runtime.
    fargate_compute_cost = (
        target_images * avg_request_ms / 1000 / 3600
        * (
            AWS_PRICES["fargate_vcpu"] * AWS_PRICES["fargate_vcpu_hour_usd"]
            + AWS_PRICES["fargate_memory_gb"] * AWS_PRICES["fargate_gb_hour_usd"]
        )
    )

    costs = {
        "lambda_compute_usd": lambda_compute_cost,
        "lambda_request_usd": lambda_request_cost,
        "fargate_compute_usd": fargate_compute_cost,
        "s3_storage_usd": s3_storage_cost,
        "s3_input_put_usd": s3_input_put_cost,
        "s3_output_put_usd": s3_output_put_cost,
        "s3_total_usd": s3_total,
        "lambda_total_usd": lambda_compute_cost + lambda_request_cost + s3_total,
        "fargate_total_usd": fargate_compute_cost + s3_total,
        "target_images": target_images,
        "success_rate": success_rate,
        "avg_input_bytes": avg_input_bytes,
        "avg_output_bytes": avg_output_bytes,
        "avg_processing_ms": avg_processing_ms,
        "avg_request_ms": avg_request_ms,
    }

    return {
        "image_count": image_count,
        "success_count": len(success_rows),
        "rejected_count": rejected_count,
        "api_error_count": api_error_count,
        "batch_wall_ms": batch_wall_ms,
        "latency": latency,
        "throughput": throughput,
        "costs": costs,
    }


def _figure_to_png(fig) -> bytes:
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    return buffer.getvalue()


def build_batch_charts(
    rows: list[dict[str, Any]], metrics: dict[str, Any]
) -> list[tuple[str, str, str, bytes]]:
    """Return the three PNG charts for the exact batch currently displayed."""
    charts: list[tuple[str, str, str, bytes]] = []
    latency_rows = [
        row for row in rows if row.get("processing_ms") is not None
    ]
    latency_values = [float(row["processing_ms"]) for row in latency_rows]

    # Chart 1: actual processor latency for each uploaded image and batch percentiles.
    if latency_rows:
        labels = [str(row.get("filename", "image")) for row in latency_rows]
        fig, ax = plt.subplots(figsize=(max(9, len(labels) * 0.55), 5.2))
        bars = ax.bar(range(len(labels)), latency_values, label="Processing time")
        if len(labels) <= 30:
            ax.bar_label(bars, fmt="%.0f", padding=2, fontsize=7, rotation=90)
        stats = metrics["latency"]
        line_specs = (
            ("mean_ms", "Mean"),
            ("median_ms", "Median"),
            ("p95_ms", "P95"),
            ("p99_ms", "P99"),
        )
        for key, label in line_specs:
            value = stats.get(key)
            if value is not None:
                ax.axhline(value, linestyle="--", linewidth=1.2, label=f"{label}: {value:.1f} ms")
        ax.set_title("Độ trễ xử lý từng ảnh trong lô upload")
        ax.set_ylabel("Thời gian xử lý bên trong Image Core (ms)")
        ax.set_xlabel("Ảnh đã tải lên")
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=55, ha="right", fontsize=8)
        ax.grid(axis="y", alpha=0.25)
        ax.legend(ncols=2, fontsize=8, frameon=False)
        fig.tight_layout()
        charts.append((
            "1. Độ trễ theo từng ảnh",
            "batch_latency.png",
            "Mean, Median, P95 và P99 được tính từ processing_ms của chính lô ảnh này.",
            _figure_to_png(fig),
        ))

    # Chart 2: throughput measured from the actual upload/API round trips.
    throughput = metrics["throughput"]
    if throughput:
        labels = list(throughput.keys())
        values = [throughput[label] for label in labels]
        fig, ax = plt.subplots(figsize=(8.5, 5.0))
        bars = ax.bar(labels, values)
        ax.bar_label(bars, labels=[f"{value:.2f}" for value in values], padding=4)
        ax.set_title("Thông lượng quan sát của lô ảnh vừa xử lý")
        ax.set_ylabel("Ảnh/giây")
        ax.set_xlabel("Phạm vi lô ảnh")
        ax.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        charts.append((
            "2. Thông lượng của lô upload",
            "batch_throughput.png",
            "Toàn lô dùng số ảnh backend đã trả kết quả chia thời gian batch; từng loại dùng tổng request time tương ứng. Ảnh bị REJECTED vẫn được tính vì backend đã xử lý.",
            _figure_to_png(fig),
        ))

    # Chart 3: AWS per-1,000-image scenario projected from the selected batch.
    costs = metrics["costs"]
    labels = ["AWS Lambda\n(Serverless)", "AWS Fargate\n(Container theo batch)"]
    compute = [
        costs["lambda_compute_usd"] + costs["lambda_request_usd"],
        costs["fargate_compute_usd"],
    ]
    shared_s3 = costs["s3_total_usd"]
    totals = [compute[0] + shared_s3, compute[1] + shared_s3]
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    positions = range(len(labels))
    ax.bar(positions, compute, label="Compute + request")
    ax.bar(positions, [shared_s3, shared_s3], bottom=compute, label="S3 request + lưu trữ 1 tháng")
    for index, total in enumerate(totals):
        ax.text(index, total + max(totals + [0.001]) * 0.025, f"${total:.4f}", ha="center", weight="bold")
    ax.set_xticks(list(positions), labels)
    ax.set_ylabel("Chi phí ước tính (USD / 1.000 ảnh)")
    ax.set_title("Chi phí AWS ước tính từ chính lô ảnh đã upload")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    charts.append((
        "3. Chi phí AWS ước tính trên 1.000 ảnh",
        "batch_aws_cost_per_1000.png",
        "Ngoại suy từ thời gian xử lý, thời gian request, dung lượng và tỷ lệ thành công của lô hiện tại; đây là ước tính, không phải số đo trên AWS.",
        _figure_to_png(fig),
    ))

    return charts
