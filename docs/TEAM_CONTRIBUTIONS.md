# Phân công và hình thức bàn giao của nhóm

Repository: [`HDA175/NCKH_StudentImage`](https://github.com/HDA175/NCKH_StudentImage)

Tài liệu này phân biệt **commit có thể kiểm tra trên GitHub** với **sản phẩm bàn giao ngoài repository**. Không gán commit của một thành viên cho thành viên khác.

## 1. Hà Đức Anh

- Phụ trách mô-đun Image Core: xác thực ảnh đầu vào, áp dụng EXIF, tích hợp YuNet, kiểm tra số khuôn mặt và chuẩn hóa riêng cho ảnh thẻ/ảnh minh chứng.
- Xây dựng CLI, bộ kiểm thử mô-đun, tài liệu thuật toán và các công cụ hỗ trợ đánh giá/kiểm tra bộ ảnh.
- Sản phẩm chính: `image_core/`, `models/`, `scripts/process_image_cli.py`, `tests/`, `docs/algorithm_and_image_evaluation.md`.
- Commit tiêu biểu: [`6fd9efc`](https://github.com/HDA175/NCKH_StudentImage/commit/6fd9efcb0000725141fcb451877b5f901ee6ced7) (xây dựng mô-đun xử lý ảnh); [`21442fb`](https://github.com/HDA175/NCKH_StudentImage/commit/21442fb13909d41318afed2ffe32765eaf3e0769) (chuẩn bị bộ demo và sản phẩm bàn giao).

## 2. Văn Thành Tài

- Phụ trách tích hợp backend FastAPI, API nhận ảnh, lưu trữ RustFS tương thích S3, kết nối SQL Server và giao diện Streamlit.
- Tổ chức các bucket `raw-images`, `normalized-images` và bảng nhật ký `dbo.ImageJobs`; tích hợp luồng hiển thị lịch sử và ảnh trước/sau xử lý.
- Sản phẩm chính: `backend/api.py`, `backend/db.py`, `backend/storage.py`, `frontend/app.py`, cấu hình và dependency tích hợp.
- Commit tích hợp tiêu biểu: [`6c281b7`](https://github.com/HDA175/NCKH_StudentImage/commit/6c281b74409b8a16f08bf00d8ee542271d6ae3a0).

## 3. Trần Anh Dũng

- Phụ trách phần phân tích benchmark Serverless/Container được bàn giao: tổng hợp Mean, Median, P95, P99, throughput; tính/đối chiếu chi phí ước tính trên 1.000 ảnh; chuẩn bị biểu đồ và nội dung báo cáo/slide theo phần việc được giao.
- **Hình thức bàn giao:** phần việc của Trần Anh Dũng được bàn giao qua các tệp kết quả/tài liệu riêng của nhóm, không được commit trực tiếp vào repository trong giai đoạn này. Vì vậy, lịch sử GitHub hiện không có commit mang tên Trần Anh Dũng; không dùng commit của Hà Đức Anh hoặc Văn Thành Tài để thay thế bằng chứng đóng góp của Dũng.
- Sản phẩm cần đối chiếu khi nộp: các tệp CSV benchmark đầu vào được bàn giao, bảng tính chỉ số, ba biểu đồ PNG và phần nội dung báo cáo/slide tương ứng. Nếu các tệp này được bổ sung vào repo ở giai đoạn sau, cần mở pull request với tác giả thực hiện và mô tả rõ nguồn dữ liệu.

## 4. Lưu ý về số liệu và phạm vi

- Biểu đồ pilot được tạo từ môi trường local không thay thế CSV benchmark đo trực tiếp trên AWS Lambda và Container.
- Phần chi phí AWS ở prototype là ước tính theo giả định giá và số đo local; không phải hóa đơn hay số liệu triển khai AWS thực tế.
- Khi đối chiếu đóng góp, dùng commit, pull request hoặc tệp bàn giao có thể mở/kiểm tra; không ghi nhận chung chung kiểu “đã hỗ trợ nhóm”.
