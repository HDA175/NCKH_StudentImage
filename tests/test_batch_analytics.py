from frontend.batch_analytics import (
    batch_fingerprint,
    build_batch_charts,
    calculate_batch_metrics,
    infer_batch_image_type,
)


def sample_rows():
    return [
        {
            "filename": "idcard_01.jpg",
            "image_type": "id_card",
            "status": "COMPLETED",
            "success": True,
            "processing_ms": 120.0,
            "request_elapsed_ms": 180.0,
            "input_size_bytes": 120_000,
            "output_size_bytes": 45_000,
        },
        {
            "filename": "idcard_02.jpg",
            "image_type": "id_card",
            "status": "REJECTED",
            "success": False,
            "processing_ms": 240.0,
            "request_elapsed_ms": 300.0,
            "input_size_bytes": 150_000,
            "output_size_bytes": 0,
        },
        {
            "filename": "evidence_01.jpg",
            "image_type": "evidence",
            "status": "COMPLETED",
            "success": True,
            "processing_ms": 80.0,
            "request_elapsed_ms": 160.0,
            "input_size_bytes": 500_000,
            "output_size_bytes": 90_000,
        },
    ]


def test_batch_fingerprint_changes_with_bytes_and_image_type():
    first = [("same.jpg", b"first", "id_card")]
    assert batch_fingerprint(first) != batch_fingerprint([("same.jpg", b"second", "id_card")])
    assert batch_fingerprint(first) != batch_fingerprint([("same.jpg", b"first", "evidence")])


def test_batch_type_inference_supports_mixed_uploads_and_fallback():
    assert infer_batch_image_type("idcard_02.jpg") == "id_card"
    assert infer_batch_image_type("evidence.jpg") == "evidence"
    assert infer_batch_image_type("no_face_synthetic.png") == "id_card"
    assert infer_batch_image_type("my-photo.jpg") is None


def test_batch_metrics_are_derived_from_selected_images():
    metrics = calculate_batch_metrics(sample_rows(), batch_wall_ms=700)

    assert metrics["image_count"] == 3
    assert metrics["success_count"] == 2
    assert metrics["rejected_count"] == 1
    assert metrics["api_error_count"] == 0
    assert metrics["latency"]["mean_ms"] == 440 / 3
    assert metrics["latency"]["median_ms"] == 120.0
    assert metrics["throughput"]["Toàn bộ lô"] == 3 / 0.7
    assert "Ảnh thẻ" in metrics["throughput"]
    assert "Ảnh minh chứng" in metrics["throughput"]
    assert metrics["costs"]["success_rate"] == 2 / 3
    assert metrics["costs"]["avg_input_bytes"] == (120_000 + 150_000 + 500_000) / 3
    assert metrics["costs"]["lambda_total_usd"] > 0
    assert metrics["costs"]["fargate_total_usd"] > 0


def test_api_errors_are_not_counted_as_backend_throughput_or_s3_processing():
    rows = sample_rows() + [{
        "filename": "unreachable.jpg",
        "image_type": "id_card",
        "status": "API_ERROR",
        "success": False,
        "processing_ms": None,
        "request_elapsed_ms": 5000.0,
        "input_size_bytes": 9_000_000,
        "output_size_bytes": 0,
    }]
    metrics = calculate_batch_metrics(rows, batch_wall_ms=5700)
    assert metrics["image_count"] == 4
    assert metrics["api_error_count"] == 1
    assert metrics["throughput"]["Toàn bộ lô"] == 3 / 5.7
    assert metrics["costs"]["success_rate"] == 2 / 3
    assert metrics["costs"]["avg_input_bytes"] == (120_000 + 150_000 + 500_000) / 3


def test_batch_chart_builder_returns_three_real_png_files():
    rows = sample_rows()
    metrics = calculate_batch_metrics(rows, batch_wall_ms=700)
    charts = build_batch_charts(rows, metrics)

    assert len(charts) == 3
    assert [chart[1] for chart in charts] == [
        "batch_latency.png",
        "batch_throughput.png",
        "batch_aws_cost_per_1000.png",
    ]
    assert all(chart[3].startswith(b"\x89PNG\r\n\x1a\n") for chart in charts)
