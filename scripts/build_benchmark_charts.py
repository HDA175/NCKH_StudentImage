"""Build the three fixed-name PNG charts and AWS cost assumptions CSV/MD.

The latency and throughput charts deliberately present the existing-project
local pilot, not a fabricated Serverless-versus-Container cloud benchmark.
"""

from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports_and_charts"
RAW_CSV = REPORTS / "local_pipeline_pilot_raw.csv"
SUMMARY_CSV = REPORTS / "local_pipeline_pilot_summary.csv"
BATCH_CSV = REPORTS / "local_pipeline_pilot_batches.csv"

# On-demand public list-price model, region ap-southeast-1 (Singapore).
PRICES = {
    "region": "Asia Pacific (Singapore) ap-southeast-1",
    "lambda_memory_gb": 1.0,
    "lambda_x86_per_gb_second": 0.00001667,
    "lambda_per_million_requests": 0.20,
    "fargate_vcpu": 0.25,
    "fargate_memory_gb": 0.5,
    "fargate_vcpu_hour": 0.05056,
    "fargate_memory_gb_hour": 0.00553,
    "fargate_hours_per_month": 730,
    "s3_standard_per_gb_month": 0.025,
    "s3_put_per_1000": 0.005,
    "s3_get_per_1000": 0.0004,
    "images_per_month": 1000,
    "retention_months": 1,
    "output_put_success_rate": 0.85,
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def compute_cost() -> dict[str, float | int | str]:
    raw_rows = read_csv(RAW_CSV)
    raw_first_round = [
        row for row in raw_rows
        if row["concurrency"] == "1" and row["repeat_no"] == "1"
    ]
    successful = [row for row in raw_first_round if row["success"].lower() == "true"]
    if not raw_first_round or not successful:
        raise RuntimeError("Pilot CSV thiếu dữ liệu concurrency=1, repeat_no=1.")

    avg_raw_bytes = statistics.mean(int(row["input_size_bytes"]) for row in raw_first_round)
    avg_output_bytes = statistics.mean(int(row["output_size_bytes"]) for row in successful)
    avg_ms = statistics.mean(
        float(row["processing_ms"]) for row in raw_rows if row["concurrency"] == "1"
    )
    success_rate = len(successful) / len(raw_first_round)
    n = PRICES["images_per_month"]
    output_count = n * success_rate
    raw_gb = n * avg_raw_bytes / 1_000_000_000
    output_gb = output_count * avg_output_bytes / 1_000_000_000
    s3_storage_gb_month = (raw_gb + output_gb) * PRICES["retention_months"]
    s3_storage_cost = s3_storage_gb_month * PRICES["s3_standard_per_gb_month"]
    s3_put_input_cost = n * PRICES["s3_put_per_1000"] / 1000
    s3_get_raw_cost = n * PRICES["s3_get_per_1000"] / 1000
    s3_put_output_cost = output_count * PRICES["s3_put_per_1000"] / 1000
    s3_total = s3_storage_cost + s3_put_input_cost + s3_get_raw_cost + s3_put_output_cost
    lambda_compute = n * avg_ms / 1000 * PRICES["lambda_memory_gb"] * PRICES["lambda_x86_per_gb_second"]
    lambda_requests = n * PRICES["lambda_per_million_requests"] / 1_000_000
    lambda_total = lambda_compute + lambda_requests + s3_total
    fargate_compute = (
        PRICES["fargate_vcpu"] * PRICES["fargate_vcpu_hour"]
        + PRICES["fargate_memory_gb"] * PRICES["fargate_memory_gb_hour"]
    ) * PRICES["fargate_hours_per_month"]
    fargate_total = fargate_compute + s3_total

    return {
        **PRICES,
        "sample_count": len(raw_first_round),
        "sample_success_count": len(successful),
        "sample_success_rate": success_rate,
        "avg_raw_image_bytes": avg_raw_bytes,
        "avg_output_image_bytes_success": avg_output_bytes,
        "local_pilot_mean_processing_ms": avg_ms,
        "raw_storage_gb": raw_gb,
        "output_storage_gb": output_gb,
        "s3_storage_gb_month": s3_storage_gb_month,
        "s3_storage_cost_usd": s3_storage_cost,
        "s3_put_input_cost_usd": s3_put_input_cost,
        "s3_get_raw_cost_usd": s3_get_raw_cost,
        "s3_put_output_cost_usd": s3_put_output_cost,
        "s3_total_cost_usd": s3_total,
        "lambda_compute_cost_usd": lambda_compute,
        "lambda_request_cost_usd": lambda_requests,
        "lambda_total_cost_usd": lambda_total,
        "fargate_compute_month_cost_usd": fargate_compute,
        "fargate_total_cost_usd": fargate_total,
    }


def make_latency_chart() -> None:
    rows = [r for r in read_csv(SUMMARY_CSV) if r["image_type"] == "all"]
    rows.sort(key=lambda row: int(row["concurrency"]))
    labels = [f"{row['concurrency']} worker" for row in rows]
    metrics = ["mean_ms", "median_ms", "p95_ms", "p99_ms"]
    names = ["Mean", "Median", "P95", "P99"]
    x = list(range(len(labels)))
    width = 0.18
    fig, ax = plt.subplots(figsize=(10, 5.8))
    for i, (key, name) in enumerate(zip(metrics, names)):
        vals = [float(row[key]) for row in rows]
        offsets = [v + (i - 1.5) * width for v in x]
        bars = ax.bar(offsets, vals, width=width, label=name)
        ax.bar_label(bars, fmt="%.0f", padding=2, fontsize=8)
    ax.set_title("Độ trễ pipeline xử lý ảnh — pilot local", fontsize=14, weight="bold")
    ax.set_ylabel("Thời gian xử lý (ms)")
    ax.set_xlabel("Mức đồng thời của worker pool")
    ax.set_xticks(x, labels)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncols=4, frameon=False, loc="upper left")
    fig.text(
        0.5, 0.035,
        "60 lượt đo/mức tải • warm worker • Windows local • Không phải số liệu AWS Lambda/ECS",
        ha="center", fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(REPORTS / "benchmark_latency_comparison.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def make_throughput_chart() -> None:
    rows = read_csv(BATCH_CSV)
    levels = sorted({int(row["concurrency"]) for row in rows})
    means: list[float] = []
    mins: list[float] = []
    maxs: list[float] = []
    for level in levels:
        vals = [float(row["throughput_images_per_sec"]) for row in rows if int(row["concurrency"]) == level]
        means.append(statistics.mean(vals))
        mins.append(min(vals))
        maxs.append(max(vals))
    fig, ax = plt.subplots(figsize=(9, 5.5))
    bars = ax.bar([str(level) for level in levels], means, yerr=[
        [m - lo for m, lo in zip(means, mins)],
        [hi - m for m, hi in zip(means, maxs)],
    ], capsize=6)
    ax.bar_label(bars, labels=[f"{v:.2f}" for v in means], padding=4, fontsize=10)
    ax.set_title("Thông lượng theo mức tải — pilot local", fontsize=14, weight="bold")
    ax.set_xlabel("Số worker đồng thời")
    ax.set_ylabel("Thông lượng (ảnh/giây)")
    ax.grid(axis="y", alpha=0.25)
    fig.text(
        0.5, 0.015,
        "Trung bình 3 batch/mức tải • 20 ảnh/batch • Thanh sai số: min–max • Không phải cloud benchmark",
        ha="center", fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(REPORTS / "benchmark_throughput_comparison.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def make_cost_chart(cost: dict[str, Any]) -> None:
    labels = ["AWS Lambda\n(Serverless)", "AWS Fargate\n(Container luôn chạy)"]
    totals = [float(cost["lambda_total_cost_usd"]), float(cost["fargate_total_cost_usd"])]
    compute = [float(cost["lambda_compute_cost_usd"]) + float(cost["lambda_request_cost_usd"]),
               float(cost["fargate_compute_month_cost_usd"])]
    shared = float(cost["s3_total_cost_usd"])
    fig, ax = plt.subplots(figsize=(9.5, 5.8))
    x = [0, 1]
    bars = ax.bar(x, totals, width=0.55)
    ax.set_yscale("log")
    ax.set_ylim(0.03, max(totals) * 3)
    for bar, total in zip(bars, totals):
        ax.annotate(
            f"${total:.4f}" if total < 1 else f"${total:.2f}",
            (bar.get_x() + bar.get_width() / 2, total),
            xytext=(0, 7), textcoords="offset points", ha="center", va="bottom",
            fontsize=10, weight="bold",
        )
    ax.set_xticks(x, labels)
    ax.set_ylabel("Chi phí ước tính (USD, thang log)")
    ax.set_title("Chi phí ước tính trên 1.000 ảnh — AWS Singapore", fontsize=14, weight="bold")
    ax.grid(axis="y", alpha=0.25)
    fig.text(
        0.5, 0.09,
        f"Lambda: compute+request ${compute[0]:.4f} + S3 ${shared:.4f}. Fargate: compute ${compute[1]:.2f} + S3 ${shared:.4f}.\n"
        "Lambda 1 GB dùng mean local làm proxy; Fargate 0.25 vCPU/0.5 GB chạy 730h/tháng; S3 lưu 1 tháng. Chưa gồm VAT, egress, logs, ALB, DB và free tier.",
        ha="center", fontsize=8.2, wrap=True,
    )
    fig.tight_layout(rect=(0, 0.24, 1, 1))
    fig.savefig(REPORTS / "aws_cost_per_1000_comparison.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def write_assumptions(cost: dict[str, Any]) -> None:
    rows = [
        {"component": "AWS Region", "assumption": cost["region"], "value": cost["region"], "unit": "", "source": "https://cloudcostcalc.vercel.app/regions/ap-southeast-1"},
        {"component": "Lambda architecture", "assumption": "Linux x86, 1 GB memory, one invocation per uploaded image", "value": 1, "unit": "GB", "source": "https://aws.amazon.com/lambda/pricing/"},
        {"component": "Lambda compute price", "assumption": "On-demand list price, x86", "value": cost["lambda_x86_per_gb_second"], "unit": "USD/GB-second", "source": "https://cloudcostcalc.vercel.app/regions/ap-southeast-1"},
        {"component": "Lambda request price", "assumption": "On-demand request price", "value": cost["lambda_per_million_requests"], "unit": "USD/1M requests", "source": "https://cloudcostcalc.vercel.app/regions/ap-southeast-1"},
        {"component": "Lambda execution duration", "assumption": "Mean from local pilot (proxy only, not measured on Lambda)", "value": cost["local_pilot_mean_processing_ms"], "unit": "ms/image", "source": "reports_and_charts/local_pipeline_pilot_summary.csv"},
        {"component": "Fargate size", "assumption": "Linux x86, 0.25 vCPU and 0.5 GB RAM", "value": "0.25 vCPU / 0.5 GB", "unit": "task", "source": "https://aws.amazon.com/fargate/pricing/"},
        {"component": "Fargate vCPU rate", "assumption": "Asia Pacific Singapore on-demand", "value": cost["fargate_vcpu_hour"], "unit": "USD/vCPU-hour", "source": "https://instances.usage.ai/fargate?region=ap-southeast-1"},
        {"component": "Fargate memory rate", "assumption": "Asia Pacific Singapore on-demand", "value": cost["fargate_memory_gb_hour"], "unit": "USD/GB-hour", "source": "https://instances.usage.ai/fargate?region=ap-southeast-1"},
        {"component": "Fargate uptime", "assumption": "Always-on for 730 hours/month; all fixed compute allocated to 1,000 images/month", "value": 730, "unit": "hours/month", "source": "Explicit modelling assumption"},
        {"component": "S3 Standard storage rate", "assumption": "Singapore region list price", "value": cost["s3_standard_per_gb_month"], "unit": "USD/GB-month", "source": "https://cloudcostcalc.vercel.app/regions/ap-southeast-1"},
        {"component": "S3 PUT request price", "assumption": "PUT requests, shared request model", "value": cost["s3_put_per_1000"], "unit": "USD/1,000 requests", "source": "https://cloudtier.io/storage/aws/aws-s3-standard/"},
        {"component": "S3 GET request price", "assumption": "GET requests, shared request model", "value": cost["s3_get_per_1000"], "unit": "USD/1,000 requests", "source": "https://cloudtier.io/storage/aws/aws-s3-standard/"},
        {"component": "Image input size", "assumption": "Average bytes of 20 local demo images", "value": cost["avg_raw_image_bytes"], "unit": "bytes/image", "source": "reports_and_charts/local_pipeline_pilot_raw.csv"},
        {"component": "Image output size", "assumption": "Average successful output bytes (17 successful out of 20 first-run images)", "value": cost["avg_output_image_bytes_success"], "unit": "bytes/success", "source": "reports_and_charts/local_pipeline_pilot_raw.csv"},
        {"component": "Output write rate", "assumption": "Observed first-run success rate used as output writes ratio", "value": cost["sample_success_rate"], "unit": "fraction", "source": "reports_and_charts/local_pipeline_pilot_raw.csv"},
        {"component": "Retention", "assumption": "Input and successful output objects retained for one month", "value": 1, "unit": "month", "source": "Explicit modelling assumption"},
    ]
    write_csv(REPORTS / "aws_cost_assumptions.csv", rows)

    md = f"""# Giả định mô hình chi phí AWS trên 1.000 ảnh

## Phạm vi và cảnh báo

Đây là **ước tính kịch bản**, không phải hóa đơn AWS và không phải benchmark cloud. Hai CSV benchmark Serverless/Container do Tài bàn giao chưa có trong hai thư mục dự án được kiểm tra. Độ trễ Lambda được thay bằng mean `processing_ms` đo local ({cost['local_pilot_mean_processing_ms']:.3f} ms); hiệu năng Lambda thực tế có thể khác đáng kể do cold start, cấu hình CPU, I/O và runtime. Mô hình Container giả định một ECS Fargate task luôn chạy cả tháng; fixed cost được phân bổ cho đúng 1.000 ảnh trong tháng.

## Giả định chính

- Region: {cost['region']}.
- Serverless: AWS Lambda x86, 1 GB, 1 invocation/image; dùng local mean latency làm proxy. AWS Lambda tính tiền theo số request và thời lượng × memory (GB-second). Giá list được dùng: ${cost['lambda_x86_per_gb_second']:.8f}/GB-second và ${cost['lambda_per_million_requests']:.2f}/1M request. [AWS Lambda pricing](https://aws.amazon.com/lambda/pricing/) · [Singapore public-price listing](https://cloudcostcalc.vercel.app/regions/ap-southeast-1)
- Container: ECS AWS Fargate Linux x86, 0.25 vCPU + 0.5 GB, chạy liên tục 730 giờ/tháng. Cấu hình này nằm trong dải cấu hình hỗ trợ của Fargate; AWS tính theo vCPU, RAM và thời gian Task chạy. Giá Singapore dùng: ${cost['fargate_vcpu_hour']:.5f}/vCPU-hour và ${cost['fargate_memory_gb_hour']:.5f}/GB-hour. [AWS Fargate pricing/configuration](https://aws.amazon.com/fargate/pricing/) · [Singapore Fargate rate listing](https://instances.usage.ai/fargate?region=ap-southeast-1)
- S3 Standard: 1 PUT ảnh gốc + 1 GET ảnh gốc cho mỗi ảnh; 1 PUT ảnh chuẩn hóa khi pipeline thành công. Tỷ lệ thành công quan sát trên 20 ảnh demo là {cost['sample_success_rate']:.0%}. Giữ ảnh gốc và ảnh đầu ra thành công một tháng. Giá lưu trữ ${cost['s3_standard_per_gb_month']:.3f}/GB-month; request PUT ${cost['s3_put_per_1000']:.3f}/1.000 và GET ${cost['s3_get_per_1000']:.4f}/1.000. [Singapore S3 list price](https://cloudcostcalc.vercel.app/regions/ap-southeast-1) · [S3 request price reference](https://cloudtier.io/storage/aws/aws-s3-standard/)
- Kích thước trung bình quan sát: ảnh gốc {cost['avg_raw_image_bytes']:.0f} bytes; ảnh đầu ra thành công {cost['avg_output_image_bytes_success']:.0f} bytes. Mẫu demo là ảnh stock, chỉ dùng để có giả định dung lượng/throughput, không đại diện dữ liệu sinh viên.
- Không tính VAT, data transfer out, CloudWatch Logs, API Gateway, ALB, SQL Server/RDS, MinIO/EFS, NAT Gateway, retries, Step Functions, SQS, chiết khấu và AWS Free Tier. S3 request GET/PUT prices là giá tham khảo công khai, cần kiểm tra lại AWS Pricing Calculator trước khi lập dự toán chính thức.

## Kết quả ước tính

| Hạng mục | Lambda Serverless | Fargate Container |
|---|---:|---:|
| Compute + request / Fargate compute | ${cost['lambda_compute_cost_usd'] + cost['lambda_request_cost_usd']:.6f} | ${cost['fargate_compute_month_cost_usd']:.6f} |
| S3 request + storage dùng chung | ${cost['s3_total_cost_usd']:.6f} | ${cost['s3_total_cost_usd']:.6f} |
| **Tổng / 1.000 ảnh** | **${cost['lambda_total_cost_usd']:.6f}** | **${cost['fargate_total_cost_usd']:.6f}** |

Lưu ý: Fargate total là trường hợp 1 task 0.25 vCPU/0.5 GB giữ luôn trong 730 giờ và chỉ xử lý 1.000 ảnh trong tháng. Nếu task chỉ bật theo thời gian batch, phải thay 730 giờ bằng thời gian Task thực tế. Mô hình hiện tại chưa tính phí ECR image pull, CloudWatch Logs hoặc tải dữ liệu ra Internet.
"""
    (REPORTS / "AWS_COST_MODEL_ASSUMPTIONS.md").write_text(md, encoding="utf-8")

    (REPORTS / "benchmark_data_status.md").write_text(
        """# Trạng thái dữ liệu benchmark

Đến ngày 08/12/2026, đã kiểm tra hai checkout `D:/NCKH_StudentImage` và `D:/NCKH_StudentImage_Tai`, gồm toàn bộ CSV dưới repo. Chưa tìm thấy hai file CSV benchmark thực tế của Serverless và Container do Tài bàn giao. Các CSV hiện có là nhãn ảnh, danh mục nguồn và kết quả demo, không phải dữ liệu cloud benchmark.

Các file `local_pipeline_pilot_*.csv` là phép đo local warm-worker trên 20 ảnh demo hiện có, 3 vòng lặp/mức tải 1, 2, 4 worker. Không được ghi nhãn chúng thành Serverless hoặc Container và không dùng để kết luận kiến trúc cloud nào nhanh hơn.

Khi có dữ liệu benchmark thật, dùng schema trong `serverless_benchmark_template.csv` và `container_benchmark_template.csv` (một dòng/ảnh xử lý, có `run_id`, mức tải, thời điểm batch bắt đầu/kết thúc, thời gian xử lý từng ảnh). Sau đó mới có thể tính so sánh Serverless-vs-Container theo từng mức tải.
""",
        encoding="utf-8",
    )


def main() -> int:
    REPORTS.mkdir(parents=True, exist_ok=True)
    cost = compute_cost()
    make_latency_chart()
    make_throughput_chart()
    make_cost_chart(cost)
    write_assumptions(cost)
    print(json.dumps(cost, indent=2, ensure_ascii=False))
    print("Created 3 PNG charts, cost assumptions CSV and methodology markdown.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
