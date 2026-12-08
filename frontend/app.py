import base64
import sys
from pathlib import Path
from time import perf_counter
import pandas as pd
import requests
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from frontend.batch_analytics import (
    batch_fingerprint,
    build_batch_charts,
    calculate_batch_metrics,
    infer_batch_image_type,
)

API_BASE = "http://localhost:8000"
SAMPLES_DIR = PROJECT_ROOT / "data" / "samples"
REPORTS_DIR = PROJECT_ROOT / "reports_and_charts"


def infer_type_from_filename(filename: str) -> str | None:
    """Use familiar sample prefixes as a guard against selecting the wrong mode."""
    return infer_batch_image_type(filename)

st.set_page_config(
    page_title="Hệ thống Chuẩn hóa Ảnh Sinh viên (Serverless)",
    layout="wide",
)

# Thanh trạng thái hệ thống bên trái
with st.sidebar:
    st.header("Trạng thái Hạ tầng")
    if st.button("Kiểm tra kết nối", use_container_width=True):
        st.rerun()
    try:
        health = requests.get(f"{API_BASE}/api/v1/health", timeout=5).json()
        st.success("FastAPI Backend: Hoạt động")
        if health.get("minio") == "ok":
            st.success("S3 Storage (RustFS/MinIO): Hoạt động")
        else:
            st.error(f"S3 Storage: {health.get('minio')}")
        if health.get("sql_server") == "ok":
            st.success("SQL Server: Hoạt động")
        else:
            st.error(f"SQL Server: {health.get('sql_server')}")
        st.caption(f"DB: `{health.get('sql_target')}`")
        st.caption(f"YuNet ONNX: `{'Sẵn sàng' if health.get('yunet_model') else 'Thiếu model'}`")
    except Exception:
        st.error("Chưa kết nối được FastAPI (cổng 8000)")

    st.divider()
    st.markdown(
        "**Quy chuẩn đầu ra:**\n"
        "- Định dạng: `JPEG` (< 200 KB)\n"
        "- Ảnh thẻ: `600×800` (tỷ lệ 3:4), đúng 1 khuôn mặt\n"
        "- Minh chứng: ít nhất 1 khuôn mặt (có thể nhiều người), cạnh dài tối đa `1280 px`"
    )

st.title("Hệ thống Chuẩn hóa Ảnh Sinh viên (S3 Storage + YuNet + SQL Server)")

tab1, tab2, tab3 = st.tabs([
    "1. Chuẩn hóa Ảnh Đơn lẻ",
    "2. Xử lý Hàng loạt & Bộ mẫu Demo",
    "3. Lịch sử lưu trữ & Thống kê SQL Server",
])

# ==============================================================================
# TAB 1: CHUẨN HÓA ẢNH ĐƠN LẺ
# ==============================================================================
with tab1:
    c_type, c_file = st.columns([1, 2])
    with c_type:
        single_label = st.selectbox(
            "Chọn chế độ chuẩn hóa:",
            [
                "Ảnh thẻ sinh viên (id_card)",
                "Ảnh minh chứng hoạt động (evidence)",
            ],
            key="single_mode",
        )
        single_type = "id_card" if "id_card" in single_label else "evidence"
        st.caption(f"Chế độ đang chọn: `{single_type}`")

    with c_file:
        single_file = st.file_uploader(
            "Tải lên 1 ảnh (JPG / JPEG / PNG):",
            type=["jpg", "jpeg", "png"],
            key="single_uploader",
        )

    if single_file is not None:
        raw_bytes = single_file.getvalue()
        filename_type_hint = infer_type_from_filename(single_file.name)
        col_left, col_right, col_detail = st.columns([1, 1, 1.1])

        with col_left:
            st.subheader("Ảnh gốc")
            st.image(raw_bytes, use_container_width=True)
            st.caption(f"Tên tệp: `{single_file.name}` | Gốc: `{len(raw_bytes):,} bytes`")

        if filename_type_hint and filename_type_hint != single_type:
            expected_label = "Ảnh thẻ sinh viên (id_card)" if filename_type_hint == "id_card" else "Ảnh minh chứng hoạt động (evidence)"
            st.error(
                f"Tên tệp `{single_file.name}` cho biết đây là {filename_type_hint}, "
                f"nhưng bạn đang chọn `{single_type}`. Hãy đổi chế độ sang **{expected_label}** trước khi xử lý."
            )

        if filename_type_hint == single_type or filename_type_hint is None:
            if st.button("Thực hiện chuẩn hóa", type="primary", key="btn_single"):
                with st.spinner("Đang lưu lên RustFS và xử lý qua YuNet..."):
                    resp = requests.post(
                        f"{API_BASE}/api/v1/normalize",
                        files={"file": (single_file.name, raw_bytes, single_file.type or "image/jpeg")},
                        data={"image_type": single_type},
                        timeout=60,
                    )

                if resp.status_code != 200:
                    st.error(f"Lỗi API ({resp.status_code}): {resp.text}")
                else:
                    data = resp.json()
                    with col_right:
                        st.subheader("Kết quả chuẩn hóa")
                        if data["success"] and data.get("preview_base64"):
                            norm_bytes = base64.b64decode(data["preview_base64"])
                            st.image(norm_bytes, use_container_width=True)
                            st.download_button(
                                "Tải ảnh chuẩn hóa (.jpg)",
                                data=norm_bytes,
                                file_name=f"norm_{Path(single_file.name).stem}.jpg",
                                mime="image/jpeg",
                            )
                        else:
                            st.error(f"Từ chối ({data['code']}): {data['message']}")

                    with col_detail:
                        st.subheader("Thông số kỹ thuật")
                        if data["success"]:
                            st.success(f"Job #{data['job_id']} — {data['message']}")
                        else:
                            st.warning(f"Job #{data['job_id']} — {data['code']}")

                        st.write(f"- **Độ trễ xử lý:** `{data['processing_ms']} ms`")
                        st.write(f"- **Kích thước:** `{data['source_resolution']}` → `{data['output_resolution']}`")
                        st.write(f"- **Dung lượng:** `{data['original_size_bytes']:,}` → `{data['output_size_bytes'] or 0:,} bytes`")
                        st.write(f"- **Chất lượng JPEG:** `{data['jpeg_quality']}` | **Xoay bù:** `{data['orientation_correction_degrees']}°`")
                        if data["face_count"] is not None:
                            st.write(f"- **Số khuôn mặt phát hiện:** `{data['face_count']}`")
                        st.code(
                            f"Raw:  {data['raw_bucket_path']}\nNorm: {data['normalized_bucket_path']}",
                            language="text",
                        )
                        with st.expander("Chi tiết JSON trả về"):
                            st.json({k: v for k, v in data.items() if k != "preview_base64"})

# ==============================================================================
# TAB 2: XỬ LÝ HÀNG LOẠT & BỘ MẪU DEMO
# ==============================================================================
with tab2:
    st.markdown(
        "Chọn nhiều ảnh từ máy tính hoặc dùng bộ ảnh mẫu. Sau khi nhấn **Chạy chuẩn hóa**, "
        "hệ thống sẽ tạo ba biểu đồ chỉ từ kết quả của đúng lô ảnh vừa xử lý."
    )
    batch_source = st.radio(
        "Nguồn dữ liệu hàng loạt:",
        ["Chọn nhiều tệp từ máy tính", "Quét thư mục cục bộ data/samples/"],
        horizontal=True,
        key="batch_source",
    )

    batch_items: list[tuple[str, bytes, str]] = []

    if batch_source == "Chọn nhiều tệp từ máy tính":
        b_mode = st.selectbox(
            "Loại ảnh mặc định cho tệp không nhận dạng được từ tên:",
            ["Ảnh thẻ sinh viên (id_card)", "Ảnh minh chứng hoạt động (evidence)"],
            key="batch_default_mode",
        )
        default_type = "id_card" if "id_card" in b_mode else "evidence"
        multi_files = st.file_uploader(
            "Chọn danh sách ảnh (có thể chọn cả ảnh thẻ và ảnh minh chứng):",
            type=["jpg", "jpeg", "png"],
            accept_multiple_files=True,
            key="batch_uploader",
        )
        if multi_files:
            type_preview = []
            for uploaded_file in multi_files:
                inferred_type = infer_type_from_filename(uploaded_file.name)
                selected_type = inferred_type or default_type
                batch_items.append((uploaded_file.name, uploaded_file.getvalue(), selected_type))
                type_preview.append({
                    "Tên tệp": uploaded_file.name,
                    "Loại ảnh áp dụng": "Ảnh thẻ" if selected_type == "id_card" else "Ảnh minh chứng",
                    "Cách xác định": "Tự nhận dạng theo tên tệp" if inferred_type else "Theo loại mặc định đã chọn",
                    "Dung lượng (KB)": round(uploaded_file.size / 1024, 1),
                })
            st.caption("Có thể trộn hai loại ảnh trong cùng một lô. Tên bắt đầu bằng `idcard_`, `id_card_`, `evidence_` sẽ được tự phân loại; tên khác dùng loại mặc định bên trên.")
            st.dataframe(pd.DataFrame(type_preview), use_container_width=True, hide_index=True)
    else:
        sample_files = sorted(
            [p for p in SAMPLES_DIR.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
        ) if SAMPLES_DIR.exists() else []
        st.info(f"Tìm thấy **{len(sample_files)}** tệp ảnh trong `{SAMPLES_DIR}`.")
        for p in sample_files:
            inferred_type = infer_type_from_filename(p.name) or "id_card"
            batch_items.append((p.name, p.read_bytes(), inferred_type))

    current_fingerprint = batch_fingerprint(batch_items) if batch_items else None
    if batch_items:
        st.info(f"Đã chọn **{len(batch_items)} ảnh**. Biểu đồ sẽ được tạo sau khi xử lý xong lô ảnh này.")

    if batch_items and st.button(f"Chạy chuẩn hóa và tạo 3 biểu đồ ({len(batch_items)} ảnh)", type="primary", key="btn_batch_run"):
        progress = st.progress(0)
        summary_rows: list[dict[str, object]] = []
        batch_started = perf_counter()
        for idx, (fname, fbytes, ftype) in enumerate(batch_items, start=1):
            request_started = perf_counter()
            try:
                resp = requests.post(
                    f"{API_BASE}/api/v1/normalize",
                    files={"file": (fname, fbytes, "image/png" if fname.lower().endswith(".png") else "image/jpeg")},
                    data={"image_type": ftype},
                    timeout=90,
                )
                request_elapsed_ms = (perf_counter() - request_started) * 1000
                if resp.status_code == 200:
                    res = resp.json()
                    succeeded = bool(res.get("success"))
                    input_size = int(res.get("original_size_bytes") or len(fbytes))
                    output_size = int(res.get("output_size_bytes") or 0)
                    summary_rows.append({
                        "job_id": res.get("job_id"),
                        "filename": fname,
                        "image_type": ftype,
                        "status": "COMPLETED" if succeeded else "REJECTED",
                        "success": succeeded,
                        "code": res.get("code", "UNKNOWN"),
                        "face_count": res.get("face_count"),
                        "output_resolution": res.get("output_resolution"),
                        "processing_ms": float(res["processing_ms"]) if res.get("processing_ms") is not None else None,
                        "request_elapsed_ms": round(request_elapsed_ms, 2),
                        "input_size_bytes": input_size,
                        "output_size_bytes": output_size,
                        "message": res.get("message", ""),
                    })
                else:
                    summary_rows.append({
                        "job_id": None, "filename": fname, "image_type": ftype,
                        "status": "API_ERROR", "success": False,
                        "code": f"HTTP_{resp.status_code}", "face_count": None,
                        "output_resolution": None, "processing_ms": None,
                        "request_elapsed_ms": round(request_elapsed_ms, 2),
                        "input_size_bytes": len(fbytes), "output_size_bytes": 0,
                        "message": resp.text[:500],
                    })
            except requests.RequestException as exc:
                request_elapsed_ms = (perf_counter() - request_started) * 1000
                summary_rows.append({
                    "job_id": None, "filename": fname, "image_type": ftype,
                    "status": "API_ERROR", "success": False,
                    "code": "REQUEST_ERROR", "face_count": None,
                    "output_resolution": None, "processing_ms": None,
                    "request_elapsed_ms": round(request_elapsed_ms, 2),
                    "input_size_bytes": len(fbytes), "output_size_bytes": 0,
                    "message": str(exc)[:500],
                })
            progress.progress(idx / len(batch_items))

        batch_wall_ms = (perf_counter() - batch_started) * 1000
        st.session_state["last_batch_result"] = {
            "fingerprint": current_fingerprint,
            "rows": summary_rows,
            "batch_wall_ms": batch_wall_ms,
        }

    saved_batch = st.session_state.get("last_batch_result")
    if saved_batch and current_fingerprint and saved_batch.get("fingerprint") == current_fingerprint:
        rows = saved_batch["rows"]
        metrics = calculate_batch_metrics(rows, float(saved_batch["batch_wall_ms"]))
        st.divider()
        st.subheader("Kết quả và 3 biểu đồ của lô ảnh vừa upload")
        metric_columns = st.columns(5)
        metric_columns[0].metric("Tổng ảnh", metrics["image_count"])
        metric_columns[1].metric("Thành công", metrics["success_count"])
        metric_columns[2].metric("Từ chối", metrics["rejected_count"])
        metric_columns[3].metric("Lỗi API", metrics["api_error_count"])
        metric_columns[4].metric("Throughput API", f"{metrics['throughput'].get('Toàn bộ lô', 0.0):.2f} ảnh/s")

        latency = metrics["latency"]
        if latency["count"]:
            latency_columns = st.columns(4)
            latency_columns[0].metric("Mean", f"{latency['mean_ms']:.1f} ms")
            latency_columns[1].metric("Median", f"{latency['median_ms']:.1f} ms")
            latency_columns[2].metric("P95", f"{latency['p95_ms']:.1f} ms")
            latency_columns[3].metric("P99", f"{latency['p99_ms']:.1f} ms")

        result_table = pd.DataFrame([
            {
                "JobID": row["job_id"],
                "Tên tệp": row["filename"],
                "Loại ảnh": row["image_type"],
                "Trạng thái": row["status"],
                "Mã kết quả": row["code"],
                "Số mặt": row["face_count"],
                "Đầu ra (px)": row["output_resolution"],
                "Gốc (KB)": round(row["input_size_bytes"] / 1024, 1),
                "Sau xử lý (KB)": round(row["output_size_bytes"] / 1024, 1),
                "Xử lý (ms)": row["processing_ms"],
                "Request (ms)": row["request_elapsed_ms"],
                "Thông báo": row["message"],
            }
            for row in rows
        ])
        st.dataframe(result_table, use_container_width=True, hide_index=True)
        st.download_button(
            "Tải kết quả lô ảnh (.csv)",
            data=result_table.to_csv(index=False).encode("utf-8-sig"),
            file_name="batch_image_results.csv",
            mime="text/csv",
        )

        charts = build_batch_charts(rows, metrics)
        chart_columns = st.columns(2)
        for index, (title, filename, note, png_bytes) in enumerate(charts):
            if index < 2:
                with chart_columns[index]:
                    st.markdown(f"**{title}**")
                    st.image(png_bytes, use_container_width=True)
                    st.caption(note)
                    st.download_button(
                        "Tải biểu đồ PNG",
                        data=png_bytes,
                        file_name=filename,
                        mime="image/png",
                        key=f"download_{filename}",
                    )
            else:
                st.markdown(f"**{title}**")
                st.image(png_bytes, use_container_width=True)
                st.caption(note)
                st.download_button(
                    "Tải biểu đồ PNG",
                    data=png_bytes,
                    file_name=filename,
                    mime="image/png",
                    key=f"download_{filename}",
                )

        costs = metrics["costs"]
        st.caption(
            "Giả định chi phí: AWS Singapore; Lambda x86 1 GB; Fargate 0,25 vCPU/0,5 GB chỉ chạy trong thời gian xử lý lô; "
            "S3 Standard lưu 1 tháng. Thời gian local là proxy để ngoại suy, không phải số đo trên AWS; chưa gồm VAT, "
            "data transfer, CloudWatch Logs, API Gateway/ALB, database và Free Tier."
        )
        cost_table = pd.DataFrame([
            {"Kiến trúc": "AWS Lambda (Serverless)", "Compute (USD)": costs["lambda_compute_usd"], "Request (USD)": costs["lambda_request_usd"], "S3 (USD)": costs["s3_total_usd"], "Tổng / 1.000 ảnh (USD)": costs["lambda_total_usd"]},
            {"Kiến trúc": "AWS Fargate (container theo batch)", "Compute (USD)": costs["fargate_compute_usd"], "Request (USD)": 0.0, "S3 (USD)": costs["s3_total_usd"], "Tổng / 1.000 ảnh (USD)": costs["fargate_total_usd"]},
        ])
        st.dataframe(cost_table, use_container_width=True, hide_index=True)
    elif saved_batch and batch_items:
        st.info("Danh sách ảnh hiện tại đã thay đổi so với lô đã chạy. Nhấn **Chạy chuẩn hóa** để tạo lại ba biểu đồ theo đúng danh sách mới.")
    elif not batch_items:
        st.info("Hãy chọn ít nhất một ảnh. Ba biểu đồ sẽ xuất hiện sau khi lô ảnh được xử lý.")

    with st.expander("Biểu đồ pilot tham chiếu trên bộ 20 ảnh mẫu (không phải kết quả của lô upload hiện tại)"):
        st.warning(
            "Đây là kết quả benchmark pilot local đã lưu sẵn. Khi bạn upload và chạy một lô ảnh mới, "
            "ba biểu đồ động ở phía trên sẽ được tính lại từ chính lô đó."
        )
        pilot_specs = [
            ("benchmark_latency_comparison.png", "Độ trễ pilot chung"),
            ("benchmark_throughput_comparison.png", "Thông lượng pilot chung"),
            ("aws_cost_per_1000_comparison.png", "Chi phí pilot chung"),
        ]
        for start in (0, 2):
            cols = st.columns(2)
            for col, (filename, label) in zip(cols, pilot_specs[start:start + 2]):
                path = REPORTS_DIR / filename
                with col:
                    if path.is_file():
                        st.markdown(f"**{label}**")
                        st.image(str(path), use_container_width=True)

# ==============================================================================
# TAB 3: LỊCH SỬ MINIO & THỐNG KÊ SQL SERVER
# ==============================================================================
with tab3:
    if st.button("Làm mới dữ liệu từ SQL Server", key="btn_refresh_sql"):
        st.rerun()

    try:
        jobs_resp = requests.get(f"{API_BASE}/api/v1/jobs?limit=200", timeout=10)
        items = jobs_resp.json().get("items", [])
        if not items:
            st.info("Chưa có dữ liệu trong bảng dbo.ImageJobs.")
        else:
            df = pd.DataFrame(items)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Tổng lượt xử lý", len(df))
            m2.metric("Thành công (COMPLETED)", int((df["Status"] == "COMPLETED").sum()))
            m3.metric("Từ chối (REJECTED)", int((df["Status"] == "REJECTED").sum()))
            m4.metric("Độ trễ trung bình", f"{df['ProcessingMs'].mean():.2f} ms")

            f1, f2 = st.columns(2)
            with f1:
                status_filter = st.multiselect(
                    "Lọc theo trạng thái:",
                    options=["COMPLETED", "REJECTED"],
                    default=["COMPLETED", "REJECTED"],
                )
            with f2:
                type_filter = st.multiselect(
                    "Lọc theo loại ảnh:",
                    options=sorted(df["ImageType"].dropna().unique().tolist()),
                    default=sorted(df["ImageType"].dropna().unique().tolist()),
                )

            filtered = df[df["Status"].isin(status_filter) & df["ImageType"].isin(type_filter)]
            st.dataframe(filtered, use_container_width=True)

            st.download_button(
                "Xuất báo cáo nhật ký SQL (.csv)",
                data=filtered.to_csv(index=False).encode("utf-8-sig"),
                file_name="sql_image_jobs_report.csv",
                mime="text/csv",
            )

            # Xem trực tiếp ảnh lưu trong MinIO theo JobID
            st.divider()
            st.subheader("Đối chiếu ảnh lưu trên MinIO theo JobID")
            selected_id = st.selectbox("Chọn JobID cần kiểm tra:", options=filtered["JobID"].tolist())
            row = filtered[filtered["JobID"] == selected_id].iloc[0]

            v1, v2 = st.columns(2)
            with v1:
                st.caption(f"Ảnh gốc: `{row['RawBucketPath']}`")
                st.image(f"{API_BASE}/api/v1/storage/{row['RawBucketPath']}", use_container_width=True)
            with v2:
                if pd.notna(row["NormalizedBucketPath"]) and row["NormalizedBucketPath"]:
                    st.caption(f"Ảnh chuẩn hóa: `{row['NormalizedBucketPath']}`")
                    st.image(f"{API_BASE}/api/v1/storage/{row['NormalizedBucketPath']}", use_container_width=True)
                else:
                    st.warning(f"Không có ảnh đầu ra ({row['StatusCode']}): {row['Message']}")

    except Exception as exc:
        st.error(f"Không tải được dữ liệu từ Backend: {exc}")
