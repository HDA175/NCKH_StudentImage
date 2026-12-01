"""Minimal Streamlit integration example for member Văn Thành Tài.

This is a small reference for calling Hà Đức Anh's stable process_image API.
It is not the finished 3-tab Streamlit application.
"""

from __future__ import annotations

import streamlit as st

from image_core import process_image


st.set_page_config(page_title="Student Image Standardization", layout="wide")
st.title("Student Image Standardization")
st.caption("Reference integration for image_core.process_image")

image_type_label = st.selectbox("Loại ảnh", ["Ảnh thẻ", "Ảnh minh chứng"])
image_type = "id_card" if image_type_label == "Ảnh thẻ" else "evidence"
uploaded = st.file_uploader("Chọn ảnh JPG/JPEG/PNG", type=["jpg", "jpeg", "png"])

if uploaded is not None:
    input_bytes = uploaded.getvalue()
    left, right = st.columns(2)
    with left:
        st.subheader("Ảnh gốc")
        st.image(input_bytes, use_container_width=True)
        st.caption(f"Dung lượng gốc: {len(input_bytes):,} bytes")

    if st.button("Chuẩn hóa hình ảnh", type="primary"):
        result = process_image(input_bytes, image_type)
        with right:
            st.subheader("Kết quả xử lý")
            if result["success"]:
                st.image(result["image_bytes"], use_container_width=True)
                st.success(result["message"])
                st.write(f"Định dạng: {result['format']}")
                st.write(f"Kích thước: {result['width']} × {result['height']} px")
                st.write(f"Dung lượng: {result['size_bytes']:,} bytes")
                st.write(f"Số khuôn mặt: {result['face_count']}")
                st.write(f"Hiệu chỉnh hướng bổ sung: {result.get('orientation_correction_degrees', 0)}°")
                st.write(f"Thời gian xử lý: {result['processing_ms']} ms")
                st.download_button(
                    "Tải ảnh đã chuẩn hóa",
                    data=result["image_bytes"],
                    file_name="standardized.jpg",
                    mime="image/jpeg",
                )
            else:
                st.error(f"{result['code']}: {result['message']}")
                if result.get("faces"):
                    st.write("Các khuôn mặt đã phát hiện:")
                    st.json(result["faces"])
        with st.expander("Thông tin kỹ thuật đầy đủ"):
            st.json({key: value for key, value in result.items() if key != "image_bytes"})

