import base64
from pathlib import Path
import pandas as pd
import requests
import streamlit as st

API_BASE = "http://localhost:8000"
SAMPLES_DIR = Path(__file__).resolve().parents[1] / "data" / "samples"
REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports_and_charts"


def infer_type_from_filename(filename: str) -> str | None:
    """Use familiar sample prefixes as a guard against selecting the wrong mode."""
    stem = Path(filename).stem.lower().replace("-", "_")
    if stem.startswith(("idcard", "id_card", "student_id")):
        return "id_card"
    if stem.startswith(("evidence", "minhchung", "minh_chung")):
        return "evidence"
    return None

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
    st.markdown("Tải lên nhiều ảnh cùng lúc hoặc quét trực tiếp thư mục `data/samples/` (sau khi giải nén bộ 20 ảnh mẫu).")

    st.subheader("Biểu đồ benchmark và ước tính chi phí")
    st.warning(
        "CSV benchmark Serverless/Container thực tế chưa có trong repo. Hai biểu đồ độ trễ và "
        "thông lượng bên dưới là pilot local trên bộ 20 ảnh demo, không phải kết quả so sánh cloud. "
        "Biểu đồ chi phí là mô hình ước tính theo giả định ghi trong AWS_COST_MODEL_ASSUMPTIONS.md."
    )
    chart_specs = [
        (
            "benchmark_latency_comparison.png",
            "Độ trễ — Mean, Median, P95, P99",
            "60 lượt đo/mức tải; warm worker; đơn vị ms.",
        ),
        (
            "benchmark_throughput_comparison.png",
            "Thông lượng theo số worker",
            "20 ảnh/batch; trung bình 3 batch/mức tải; đơn vị ảnh/giây.",
        ),
        (
            "aws_cost_per_1000_comparison.png",
            "Chi phí AWS ước tính trên 1.000 ảnh",
            "Lambda 1 GB so với Fargate 0.25 vCPU/0.5 GB chạy 730 giờ/tháng.",
        ),
    ]
    chart_columns = st.columns(2)
    for column, spec in zip(chart_columns, chart_specs[:2]):
        chart_path = REPORTS_DIR / spec[0]
        with column:
            st.markdown(f"**{spec[1]}**")
            if chart_path.is_file():
                st.image(str(chart_path), use_container_width=True)
                st.caption(spec[2])
            else:
                st.info(f"Chưa có biểu đồ `{spec[0]}`. Chạy scripts/build_benchmark_charts.py để tạo.")

    cost_chart = REPORTS_DIR / chart_specs[2][0]
    st.markdown(f"**{chart_specs[2][1]}**")
    if cost_chart.is_file():
        st.image(str(cost_chart), use_container_width=True)
        st.caption(chart_specs[2][2])
    else:
        st.info(f"Chưa có biểu đồ `{chart_specs[2][0]}`. Chạy scripts/build_benchmark_charts.py để tạo.")

    batch_source = st.radio(
        "Nguồn dữ liệu hàng loạt:",
        ["Chọn nhiều tệp từ máy tính", "Quét thư mục cục bộ data/samples/"],
        horizontal=True,
    )

    batch_items: list[tuple[str, bytes, str]] = []

    if batch_source == "Chọn nhiều tệp từ máy tính":
        b_mode = st.selectbox(
            "Áp dụng loại ảnh cho cả lô:",
            ["Ảnh thẻ sinh viên (id_card)", "Ảnh minh chứng hoạt động (evidence)"],
            key="batch_mode",
        )
        b_type = "id_card" if "id_card" in b_mode else "evidence"
        multi_files = st.file_uploader(
            "Chọn danh sách ảnh:",
            type=["jpg", "jpeg", "png"],
            accept_multiple_files=True,
            key="batch_uploader",
        )
        if multi_files:
            mismatched_files = [
                (f.name, infer_type_from_filename(f.name))
                for f in multi_files
                if infer_type_from_filename(f.name) not in (None, b_type)
            ]
            if mismatched_files:
                details = ", ".join(f"{name} (gợi ý {hint})" for name, hint in mismatched_files)
                st.error(
                    f"Có tệp không khớp loại ảnh đang chọn ({b_type}): {details}. "
                    "Hãy tách riêng lô ảnh hoặc chọn lại loại ảnh trước khi chạy."
                )
            else:
                for f in multi_files:
                    batch_items.append((f.name, f.getvalue(), b_type))
    else:
        sample_files = sorted(
            [p for p in SAMPLES_DIR.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
        ) if SAMPLES_DIR.exists() else []
        st.info(f"Tìm thấy **{len(sample_files)}** tệp ảnh trong `{SAMPLES_DIR}`.")
        for p in sample_files:
            inferred_type = "evidence" if "evidence" in p.stem.lower() else "id_card"
            batch_items.append((p.name, p.read_bytes(), inferred_type))

    if batch_items and st.button(f"Chạy chuẩn hóa hàng loạt ({len(batch_items)} ảnh)", type="primary"):
        progress = st.progress(0)
        summary_rows = []
        for idx, (fname, fbytes, ftype) in enumerate(batch_items, start=1):
            resp = requests.post(
                f"{API_BASE}/api/v1/normalize",
                files={"file": (fname, fbytes, "image/jpeg")},
                data={"image_type": ftype},
                timeout=30,
            )
            if resp.status_code == 200:
                res = resp.json()
                summary_rows.append({
                    "JobID": res["job_id"],
                    "Tên tệp": fname,
                    "Loại ảnh": ftype,
                    "Trạng thái": "COMPLETED" if res["success"] else "REJECTED",
                    "Mã kết quả": res["code"],
                    "Số mặt": res["face_count"],
                    "Đầu ra (px)": res["output_resolution"],
                    "Dung lượng (KB)": round((res["output_size_bytes"] or 0) / 1024, 1),
                    "Thời gian (ms)": res["processing_ms"],
                    "Thông báo": res["message"],
                })
            progress.progress(idx / len(batch_items))

        if summary_rows:
            df_batch = pd.DataFrame(summary_rows)
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Tổng ảnh chạy", len(df_batch))
            c2.metric("Đạt chuẩn", int((df_batch["Trạng thái"] == "COMPLETED").sum()))
            c3.metric("Bị từ chối", int((df_batch["Trạng thái"] == "REJECTED").sum()))
            c4.metric("Độ trễ TB", f"{df_batch['Thời gian (ms)'].mean():.2f} ms")
            st.dataframe(df_batch, use_container_width=True)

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
