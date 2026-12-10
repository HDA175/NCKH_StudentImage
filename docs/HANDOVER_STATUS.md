# Trạng thái bàn giao repository

## 1. Sản phẩm trong repository

- `image_core/`: xác thực ảnh JPG/PNG, xử lý EXIF, phát hiện khuôn mặt bằng YuNet, chuẩn hóa ảnh thẻ/ảnh minh chứng và nén JPEG dưới giới hạn cấu hình.
- `models/`: mô hình YuNet ONNX, thông tin giấy phép và hướng dẫn xác minh/tải mô hình.
- `backend/`: FastAPI, kết nối object storage tương thích S3 và SQL Server.
- `frontend/`: giao diện Streamlit ba tab và thống kê batch/biểu đồ.
- `tests/`: 19 bài kiểm thử tự động.
- `docs/`: hướng dẫn demo, mô tả thuật toán, hợp đồng tích hợp và phân công/bàn giao thành viên.

## 2. Kiểm thử và CI

- Chạy local: `py -m pytest -q`.
- Kết quả xác nhận tại máy phát triển trong lần hoàn thiện nộp bài: **19 passed**.
- GitHub Actions workflow: `.github/workflows/tests.yml`; chạy khi push, pull request hoặc `workflow_dispatch`.
- Các test được thiết kế độc lập với ảnh người thật: tạo ảnh tổng hợp trong test, dùng detector giả lập ở các bài kiểm tra không cần kiểm chứng YuNet thật; một số test vẫn nạp model YuNet đi kèm để xác minh model và nhánh từ chối ảnh không có khuôn mặt.

## 3. Ảnh mẫu và quyền sử dụng

- Chỉ giữ ảnh tổng hợp không có người `data/demo/no_face_synthetic.png` trong repository làm fixture âm.
- Ảnh Pexels người thật không được phân phối trong Git repository. Metadata nguồn được giữ tại `data/samples/sources.csv`; thư mục `data/samples/` bị `.gitignore` loại trừ để ảnh chỉ tồn tại cục bộ trên máy có quyền sử dụng.
- Bộ nhãn `data/labels.csv` là metadata của bộ ảnh từng dùng cục bộ. Các script audit bộ 20 ảnh chỉ chạy khi người dùng đã tự chuẩn bị đầy đủ ảnh hợp lệ và nhãn tương ứng.

## 4. Phạm vi triển khai

Prototype hiện chạy cục bộ theo luồng Streamlit → FastAPI → Image Core → RustFS (S3-compatible) → SQL Server. Chưa có Lambda function, S3 event notification, SQS/Step Functions hoặc triển khai AWS thực tế. Biểu đồ chi phí AWS trong prototype là ước tính từ số đo local và giả định đơn giá, không phải benchmark cloud.

## 5. Bàn giao thành viên

Phân công và bằng chứng cho từng thành viên được ghi trong [`TEAM_CONTRIBUTIONS.md`](TEAM_CONTRIBUTIONS.md). Cụ thể, phần Trần Anh Dũng được nhóm ghi nhận là bàn giao bằng CSV/bảng phân tích, biểu đồ và nội dung báo cáo/slide riêng; không có commit cá nhân trong Git history của repository.

## 6. Trước khi nộp

1. Xác nhận GitHub Actions của commit cuối hoàn tất thành công.
2. Xác nhận pull request/commit có nội dung thay đổi đã được đưa vào nhánh chính theo yêu cầu giảng viên.
3. Gắn tag `ban-nop-2` vào commit cuối sau khi các thay đổi được chốt.
4. Nộp URL repository và tên tag `ban-nop-2` trên Moodle.
