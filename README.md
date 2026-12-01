# NCKH Student Image Standardization – Module của Hà Đức Anh

Phạm vi: mô-đun Python xử lý ảnh cho bản demo đề tài. Sản phẩm dự kiến gồm `image_core/`, 300 ảnh mẫu, 10 ảnh demo, `labels.csv`, kết quả đánh giá Precision/Recall/F1 và nội dung thuật toán trong báo cáo.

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
py .\scripts\process_image_cli.py --input .\data\demo\demo1.png --type id_card
py .\scripts\process_image_cli.py --input .\data\demo\evidence.jpg --type evidence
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

image_bytes = Path("data/demo/demo1.png").read_bytes()
result = process_image(image_bytes, "id_card")

if result["success"]:
    Path("outputs/standardized.jpg").write_bytes(result["image_bytes"])
    print(result["width"], result["height"], result["size_bytes"])
else:
    print(result["code"], result["message"])
```

`image_type` nhận `id_card`/`anh_the` hoặc `evidence`/`minh_chung`. Ảnh thẻ cần model YuNet trong `models/`; model ONNX đã được đặt trong dự án và có thể tải lại bằng script ở trên. Ảnh minh chứng không bắt buộc chạy nhận diện khuôn mặt.

Kết quả là dictionary thống nhất: `success`, `code`, `message`, `image_bytes`, `format`, `width`, `height`, `size_bytes`, `original_size_bytes`, `face_count`, `faces` và `processing_ms`.

## 5. Quy tắc xử lý

- Xác thực dựa trên nội dung thực tế của tệp, không dựa riêng vào đuôi file.
- Chỉ chấp nhận ảnh JPEG/JPG và PNG; ảnh đầu ra được chuẩn hóa thành JPEG.
- Áp dụng hướng xoay EXIF trước khi crop/resize.
- Ảnh thẻ: chỉ tiếp tục nếu YuNet phát hiện đúng một khuôn mặt; crop 3:4 theo khuôn mặt và resize mục tiêu 600×800.
- Ảnh minh chứng: giữ tỷ lệ khung hình và giới hạn cạnh dài tối đa 1280 px.
- Nén JPEG để dung lượng đầu ra nhỏ hơn 200.000 bytes. Nếu không thể đạt giới hạn với kích thước tối thiểu, hệ thống trả lỗi thay vì báo thành công sai.
- Ảnh người dùng tải lên không được ghi xuống đĩa tự động bởi mô-đun.

## 6. Chạy kiểm thử

```powershell
py -m pytest -q
```

Các test hiện có kiểm tra xác thực JPEG/PNG, từ chối byte giả, EXIF, xử lý ảnh minh chứng, model YuNet và trường hợp ảnh thẻ không có khuôn mặt. Luồng ảnh thẻ có đúng một khuôn mặt cũng đã được smoke-test trên ảnh mẫu kỹ thuật; nhóm vẫn cần kiểm thử trên ảnh thuộc bộ dữ liệu được phép sử dụng.

## 7. Cấu trúc dữ liệu

Đặt ảnh mẫu trong `data/samples/`, ảnh trình diễn trong `data/demo/`. Mỗi dòng `data/labels.csv` mô tả một ảnh với các cột:

`filename,image_type,split,face_count,label,notes`

Với ảnh thẻ, `face_count` là số khuôn mặt do người gán nhãn kiểm tra thủ công; `label` ghi `valid` nếu đúng một khuôn mặt, ngược lại ghi `invalid`. Dùng `split` là `train`, `validation` hoặc `test`. Đường dẫn `filename` mặc định tính từ `data/samples/`. Không đưa ảnh cá nhân lên GitHub nếu chưa được phép sử dụng và chưa ẩn danh phù hợp. `labels.csv` hiện chỉ là file khung, chưa chứa nhãn thật.

Chạy `py .\scripts\create_labels_template.py` để tự tạo các dòng nhãn trống tương ứng với ảnh đã đặt trong `data/samples/`; script không tự đoán `face_count` hoặc `label`.

Sau khi bổ sung ảnh và nhãn, chạy `py .\scripts\audit_dataset.py` để kiểm tra số lượng ảnh, ảnh trùng, định dạng thực tế, thiếu nhãn và tính nhất quán giữa `face_count` với `label` trước khi đánh giá F1.

Ảnh `no_face_synthetic.png` trong `data/demo/` là ảnh cảnh trường học tổng hợp, chỉ dùng kiểm thử nhánh không có khuôn mặt; không tính vào bộ 300 ảnh nghiên cứu hoặc dùng tính F1. `demo_manifest.csv` liệt kê các tình huống demo; `sample.png` được đánh dấu trùng với `demo2.jpg` và bị loại khỏi gallery. Ảnh `evidence.jpg` được chạy ở hai luồng: `evidence` để chuẩn hóa ảnh minh chứng và `id_card` để minh họa từ chối ảnh có 22 khuôn mặt.

Tạo gallery ảnh đầu vào/đầu ra có đánh dấu vị trí khuôn mặt và bảng thông số:

```powershell
py .\scripts\build_demo_gallery.py
```

Kết quả nằm tại `outputs/demo_gallery.jpg` và `outputs/demo_summary.csv`.

### Đánh giá YuNet trên tập test

Sau khi điền nhãn thật và đặt ảnh trong `data/samples/`, chạy:

```powershell
py .\scripts\evaluate_dataset.py --split test
```

Chương trình đánh giá bài toán phân loại ảnh thẻ **đạt/không đạt điều kiện đúng một khuôn mặt**. Đây không phải metric nhận diện danh tính. Kết quả dự đoán được lưu tại `outputs/predictions.csv`. Chỉ báo cáo F1-score sau khi có đủ ảnh test và nhãn chuẩn được người kiểm tra xác nhận.

## 8. Giới hạn cần biết

F1-score 95% là mục tiêu đánh giá, không phải kết quả được bảo đảm trước. Cần có nhãn chuẩn do người gán nhãn kiểm tra, định nghĩa rõ lớp/tiêu chí đúng-sai và đo trên tập đánh giá tách biệt. YuNet là bộ phát hiện khuôn mặt; ngưỡng confidence và quy tắc crop cần được kiểm tra trên dữ liệu thực tế của đề tài.

