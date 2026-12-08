# NCKH Student Image Standardization – Module của Hà Đức Anh

Phạm vi: mô-đun Python xử lý ảnh cho bản demo đề tài. Quy mô dữ liệu demo được thu gọn còn **20 ảnh Pexels có nguồn/giấy phép ghi trong `data/samples/sources.csv`**: 10 ảnh đơn, 2 ảnh nhóm dùng kiểm tra nhánh ảnh thẻ nhiều mặt và 8 ảnh minh chứng hoạt động. Đây là ảnh stock để kiểm thử pipeline, không phải ảnh sinh viên TDMU và không đại diện cho dữ liệu nghiên cứu thực tế.

## 1. Môi trường

Máy phát triển đã được kiểm tra với Python 3.14.7. `opencv-contrib-python-headless` được ghim ở bản 4.13.0.92 để dùng API YuNet với model tĩnh 2023mar.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

Nếu PowerShell chặn kích hoạt môi trường ảo, có thể cài bằng `py -m pip install -r requirements.txt` mà không kích hoạt `.venv`.

## 2. Chạy thử một ảnh riêng lẻ

```powershell
py .\scripts\process_image_cli.py --input .\data\samples\idcard_01.jpg --type id_card
py .\scripts\process_image_cli.py --input .\data\samples\evidence_01.jpg --type evidence
```

Ảnh đầu ra và JSON mô tả kết quả được ghi vào `outputs/`.

## 3. Tải mô hình YuNet

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\download_yunet_model.ps1
```

Script kiểm tra SHA-256 của model sau khi tải. Nếu giá trị không khớp, file sẽ bị xóa và script báo lỗi.

## 4. Sử dụng hàm chuẩn

```python
from pathlib import Path
from image_core import process_image

image_bytes = Path("data/samples/idcard_01.jpg").read_bytes()
result = process_image(image_bytes, "id_card")

if result["success"]:
    Path("outputs/standardized.jpg").write_bytes(result["image_bytes"])
    print(result["width"], result["height"], result["size_bytes"])
else:
    print(result["code"], result["message"])
```

`image_type` nhận `id_card`/`anh_the` hoặc `evidence`/`minh_chung`. Cả hai nhánh đều dùng YuNet: ảnh thẻ phải có đúng một khuôn mặt; ảnh minh chứng phải có ít nhất một khuôn mặt và cho phép nhiều người. Nhánh minh chứng dùng ngưỡng confidence 0,50 để tăng khả năng nhận diện người ở xa; ảnh vẫn giữ nguyên tỷ lệ và không crop theo khuôn mặt.

Kết quả là dictionary thống nhất: `success`, `code`, `message`, `image_bytes`, `format`, `width`, `height`, `size_bytes`, `original_size_bytes`, `face_count`, `faces` và `processing_ms`.

## 5. Quy tắc xử lý

- Xác thực dựa trên nội dung thực tế của tệp, không dựa riêng vào đuôi file.
- Chỉ chấp nhận ảnh JPEG/JPG và PNG; ảnh đầu ra được chuẩn hóa thành JPEG.
- Áp dụng hướng xoay EXIF trước khi crop/resize.
- Ảnh thẻ: chỉ tiếp tục nếu YuNet phát hiện đúng một khuôn mặt; crop 3:4 theo khuôn mặt và resize mục tiêu 600×800. YuNet dùng ngưỡng confidence 0,70, chạy trên ảnh thu nhỏ tối đa 1920px cạnh dài để giảm độ trễ; bounding box được quy đổi về tọa độ ảnh gốc. Phiên model YuNet được cache trong worker để tránh khởi tạo ONNX lặp lại.
- Ảnh minh chứng: YuNet phải phát hiện ít nhất một khuôn mặt (cho phép nhiều người; ngưỡng confidence 0,50); giữ tỷ lệ khung hình và giới hạn cạnh dài tối đa 1280 px, không crop theo mặt.
- Nén JPEG để dung lượng đầu ra nhỏ hơn 200.000 bytes. Nếu không thể đạt giới hạn với kích thước tối thiểu, hệ thống trả lỗi thay vì báo thành công sai.
- Ảnh người dùng tải lên không được ghi xuống đĩa tự động bởi mô-đun.

## 6. Chạy kiểm thử

```powershell
py -m pytest -q
```

Các test hiện có kiểm tra xác thực JPEG/PNG, từ chối byte giả, EXIF, xử lý ảnh minh chứng, model YuNet, trường hợp ảnh 0 mặt, ảnh xoay và quy đổi bounding box khi ảnh được thu nhỏ để phát hiện.

## 7. Cấu trúc dữ liệu

Đặt ảnh mẫu trong `data/samples/`, ảnh trình diễn trong `data/demo/`. Mỗi dòng `data/labels.csv` mô tả một ảnh với các cột:

`filename,image_type,split,face_count,label,notes`

Với ảnh thẻ, `face_count` là số khuôn mặt nhìn thấy được người kiểm tra ghi nhận; `label` mô tả điều kiện một mặt/không phải một mặt để chọn tình huống demo. 20 ảnh hiện dùng split `demo`, không phải `train` hay `test`. Nguồn ảnh, tác giả, trang Pexels và giấy phép được lưu trong `data/samples/sources.csv`. Pexels cho phép sử dụng miễn phí, attribution không bắt buộc nhưng được khuyến khích; điều khoản cũng hạn chế việc biên soạn nội dung thành bộ dữ liệu ML/AI. Vì vậy ảnh này chỉ dùng minh họa quy trình xử lý, không dùng làm benchmark hoặc công bố Precision/Recall/F1.

Chạy `py .\scripts\create_labels_template.py` để tự tạo các dòng nhãn trống tương ứng với ảnh đã đặt trong `data/samples/`; script không tự đoán `face_count` hoặc `label`.

Chạy `py .\scripts\audit_dataset.py` để kiểm tra đúng 20 ảnh, ảnh trùng, định dạng thực tế, thiếu nhãn và tính nhất quán giữa `face_count` với `label`.

20 ảnh stock trong `data/samples/` là bộ demo chính; ảnh tổng hợp `no_face_synthetic.png` trong `data/demo/` chỉ dùng kiểm thử thêm nhánh không có khuôn mặt, không tính vào 20 ảnh.

Tạo gallery ảnh đầu vào/đầu ra có đánh dấu vị trí khuôn mặt và bảng thông số:

```powershell
py .\scripts\build_sample_dataset_report.py
```

Kết quả nằm tại `outputs/sample_dataset/`: 5 trang gallery, bảng `sample_dataset_summary.csv`, ảnh đầu ra và JSON cho từng mẫu.

### Đánh giá trên dữ liệu nghiên cứu được cấp phép

Không chạy đánh giá F1 trên bộ ảnh Pexels split `demo`. Khi nhóm có dữ liệu nghiên cứu được phép sử dụng, nhãn chuẩn độc lập và split `test`, chạy:

```powershell
py .\scripts\evaluate_dataset.py --split test
```

Chương trình đánh giá bài toán phân loại ảnh thẻ **đạt/không đạt điều kiện đúng một khuôn mặt**. Đây không phải metric nhận diện danh tính. Script cố ý từ chối split `demo` để không tính F1 trên ảnh Pexels.

## 8. Giới hạn cần biết

Kết quả xử lý từng ảnh demo được trình bày trong gallery và `sample_dataset_summary.csv`. Không tính Precision/Recall/F1 trên bộ Pexels. Muốn báo cáo kết quả nghiên cứu, nhóm cần bộ ảnh có quyền sử dụng cho đánh giá AI, được ẩn danh phù hợp, có nhãn chuẩn độc lập và tập test đủ lớn. YuNet là bộ phát hiện khuôn mặt; nó không nhận diện danh tính.

## 9. Pilot hiệu năng và ước tính chi phí AWS

Hiện repo chưa có hai CSV benchmark thực tế Serverless/Container. Để tận dụng bộ demo 20 ảnh hiện có, có thể chạy pilot local (không được ghi nhãn là benchmark cloud):

```powershell
py .\scripts\benchmark_local_pipeline.py --repeats 3 --levels 1 2 4
py .\scripts\build_benchmark_charts.py
```

Các kết quả local được lưu tại `reports_and_charts/local_pipeline_pilot_*.csv`. Ba biểu đồ cố định cho Tab 2 Streamlit:

- `benchmark_latency_comparison.png`
- `benchmark_throughput_comparison.png`
- `aws_cost_per_1000_comparison.png`

Giả định và nguồn giá AWS được ghi trong `reports_and_charts/AWS_COST_MODEL_ASSUMPTIONS.md` và `reports_and_charts/aws_cost_assumptions.csv`. Hai file `serverless_benchmark_template.csv` và `container_benchmark_template.csv` mô tả schema để nhận dữ liệu đo thực tế; khi có CSV gốc, cần tính lại so sánh kiến trúc thay vì dùng số liệu local pilot.

Trong Tab 2, khi chọn nhiều ảnh và bấm **Chạy chuẩn hóa và tạo 3 biểu đồ**, ứng dụng sinh biểu đồ động theo đúng lô vừa chạy: (1) thời gian xử lý từng ảnh kèm Mean/Median/P95/P99; (2) throughput tổng lô và theo loại ảnh từ thời gian request quan sát; (3) chi phí AWS ước tính trên 1.000 ảnh, ngoại suy từ thời gian xử lý/request, dung lượng ảnh và tỷ lệ thành công của lô. Kết quả và ba PNG có thể tải xuống ngay trên giao diện; thay đổi danh sách ảnh sẽ làm ẩn biểu đồ cũ cho đến khi chạy lô mới. Biểu đồ chi phí vẫn là ước tính dùng thời gian local làm proxy, không phải số đo AWS thực tế.

