# Trạng thái bàn giao – Hà Đức Anh

Ngày cập nhật: 01/12/2026.

## 1. Sản phẩm đã hoàn thiện

- `image_core/`: kiểm tra file ảnh, hiệu chỉnh EXIF, phát hiện khuôn mặt YuNet, tự thử góc xoay cho ảnh thẻ nằm ngang, crop 3:4, chuẩn hóa 600×800, resize ảnh minh chứng, nén JPEG dưới 200.000 bytes.
- `models/`: YuNet ONNX, giấy phép và hướng dẫn xác minh SHA-256.
- `requirements.txt`, `README.md`, CLI, ví dụ tích hợp Streamlit, công cụ audit dữ liệu, tạo nhãn, đánh giá chỉ số và tạo gallery.
- `data/samples/`: 20 ảnh Pexels cho demo, kèm `sources.csv` ghi tác giả/URL/giấy phép và `data/labels.csv` có nhãn thủ công.
- `outputs/sample_dataset/`: 5 trang gallery cho 20 ảnh, ảnh kết quả/JSON thành công và bảng thống kê xử lý theo từng ảnh.
- `docs/algorithm_and_image_evaluation.md`: mô tả thuật toán và kết quả demo, đã cập nhật theo code mới.
- `handover/for_tai.zip`, `handover/for_dung.zip`: hai gói bàn giao riêng.
- `handover/dataset_20_images.zip`: bộ ảnh demo, nhãn và nguồn để nhóm dùng nội bộ.

## 2. Bộ dữ liệu demo 20 ảnh

- 10 ảnh có một người, dùng minh họa nhánh ảnh thẻ.
- 2 ảnh nhóm, có lần lượt 4 và 3 người, dùng minh họa nhánh ảnh thẻ từ chối nhiều khuôn mặt.
- 8 ảnh hoạt động/lớp học, dùng minh họa nhánh `evidence`.
- Tất cả 20 file ảnh có hàng tương ứng trong `data/labels.csv` với `split=demo`; nguồn và giấy phép ghi trong `data/samples/sources.csv`.
- Đây là ảnh stock Pexels để demo pipeline, không phải ảnh sinh viên TDMU và không đại diện cho dữ liệu nghiên cứu thực tế. Pexels cho phép dùng miễn phí, attribution không bắt buộc; điều khoản hạn chế việc biên soạn nội dung thành dataset ML/AI khi chưa có quyền phù hợp.

## 3. Đánh giá demo

Audit: 20/20 ảnh, không có lỗi cấu trúc, không thiếu nhãn và không có file trùng SHA-256. 20 ảnh được gắn split `demo` và không được dùng để tính Precision/Recall/F1.

Kết quả xử lý từng ảnh được trình bày trong 5 trang gallery và `sample_dataset_summary.csv`. Có một ảnh chân dung khó mà YuNet không phát hiện được; đây là ghi chú kỹ thuật để nhóm nhìn thấy giới hạn khi demo, không phải chỉ số benchmark.

Kiểm thử code: **14 test passed** sau khi bổ sung kiểm tra ít nhất một khuôn mặt cho ảnh minh chứng. Gallery vẽ bounding box trên ảnh thu nhỏ sau khi resize để khung YuNet vẫn nhìn thấy.

## 4. Gói bàn giao cho các thành viên

### Văn Thành Tài

`handover/for_tai.zip` chứa code `image_core`, model YuNet, requirements, CLI, script kiểm tra/evaluate, ví dụ Streamlit, hợp đồng interface và ảnh demo hiện có. Bộ 20 ảnh mẫu kèm nhãn/nguồn được đóng riêng trong `handover/dataset_20_images.zip`.

### Trần Anh Dũng

`handover/for_dung.zip` chứa bản nháp Thuật toán và Đánh giá ảnh, gallery 20 ảnh và CSV thông số xử lý. Cần giữ nguyên cảnh báo rằng ảnh stock chỉ minh họa pipeline, không đại diện sinh viên TDMU và không có F1 benchmark.

## 5. GitHub

- Repository local đã có trên nhánh `main`; GitHub CLI đã được cài ở phạm vi tài khoản người dùng.
- `gh auth status` xác nhận chưa đăng nhập GitHub; chưa có remote GitHub và chưa push.
- Người dùng đã xác nhận plugin GitHub đã kết nối, nhưng các thao tác repository không xuất hiện trong danh sách công cụ được cấp cho phiên này. Cần đăng nhập GitHub CLI hoặc mở được công cụ GitHub tương ứng, sau đó tạo repository riêng tư trước khi push. Không khẳng định đã tạo/push repository.
- Ảnh stock và ảnh chân dung không được đưa vào repository công khai; bộ 20 ảnh được giữ trong ZIP riêng để bàn giao.

