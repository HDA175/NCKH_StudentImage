# Giao diện bàn giao `image_core` cho thành viên Văn Thành Tài

## 1. Thành phần cần sao chép

- Toàn bộ thư mục `image_core/`.
- Thư mục `models/`, đặc biệt `face_detection_yunet_2023mar.onnx`.
- `requirements.txt`.
- `README.md`.

Không chỉ sao chép `processor.py`: package cần các file `config.py`, `validator.py`, `face_detector.py` và model YuNet.

## 2. Giao diện gọi hàm ổn định

```python
from image_core import process_image

result = process_image(image_bytes, "id_card")
```

`image_bytes` là bytes đọc từ tệp upload. `image_type` nhận `id_card` cho ảnh thẻ hoặc `evidence` cho ảnh minh chứng.

## 3. Trường kết quả chính

| Trường | Ý nghĩa |
|---|---|
| `success` | Xử lý thành công hay thất bại |
| `code`, `message` | Mã và thông báo kết quả |
| `image_bytes` | Bytes JPEG đầu ra khi thành công |
| `format` | Định dạng đầu ra, hiện là JPEG |
| `width`, `height` | Kích thước ảnh đầu ra |
| `size_bytes` | Dung lượng ảnh đầu ra |
| `original_size_bytes` | Dung lượng ảnh gốc |
| `face_count` | Số khuôn mặt phát hiện được ở cả hai nhánh; ảnh minh chứng có thể có nhiều khuôn mặt |
| `faces` | Bounding box và confidence của YuNet |
| `orientation_correction_degrees` | Góc xoay bổ sung khi ảnh thẻ bị xoay nhưng thiếu EXIF |
| `processing_ms` | Thời gian xử lý của mô-đun |

## 4. Quy ước lưu trữ và log

Mô-đun chỉ xử lý bytes và trả bytes; không tự ghi ảnh vào MinIO hay SQL Server. Phần tích hợp của Tài chịu trách nhiệm lưu ảnh gốc/ảnh kết quả và ghi log. Nên lưu `code`, `success`, thời gian xử lý, `face_count`, kích thước/dung lượng đầu vào và đầu ra, loại ảnh và kiến trúc chạy.

## 5. Các mã lỗi thường gặp

- `INVALID_IMAGE`: tệp rỗng, không hợp lệ hoặc không phải JPG/JPEG/PNG.
- `INVALID_IMAGE_TYPE`: giá trị `image_type` không được hỗ trợ.
- `FACE_MODEL_UNAVAILABLE`: thiếu hoặc không tải được model YuNet.
- `FACE_COUNT_INVALID`: ảnh thẻ có số khuôn mặt khác 1.
- `FACE_NOT_FOUND`: ảnh minh chứng không phát hiện được khuôn mặt nào.
- `COMPRESSION_FAILED`: không thể đưa ảnh xuống giới hạn byte mà vẫn giữ kích thước tối thiểu.

## 6. Tệp ví dụ

`examples/streamlit_integration.py` là ví dụ gọi hàm từ Streamlit; đây không phải ứng dụng Streamlit 3 tab hoàn chỉnh của Tài.

