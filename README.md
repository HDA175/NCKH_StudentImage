# Hệ thống chuẩn hóa hình ảnh sinh viên

Prototype nghiên cứu và demo quy trình tiếp nhận, kiểm tra, chuẩn hóa, lưu trữ và theo dõi ảnh hồ sơ sinh viên/ảnh minh chứng hoạt động.

> **Trạng thái triển khai:** bản chạy hiện tại là prototype cục bộ gồm Streamlit, FastAPI, Image Core, RustFS (S3-compatible object storage) và SQL Server. Repository **chưa triển khai AWS Lambda, Amazon S3, SQS hoặc Step Functions thực tế**. Các thành phần AWS được dùng làm kiến trúc mục tiêu để nghiên cứu và ước tính chi phí; không trình bày kết quả local như benchmark trên AWS.

## 1. Chức năng chính

- **Ảnh thẻ (`id_card`):** kiểm tra định dạng và dữ liệu ảnh, áp dụng hướng EXIF, dùng YuNet phát hiện khuôn mặt, chỉ chấp nhận đúng một khuôn mặt, crop tỷ lệ 3:4 và resize về 600×800 pixel.
- **Ảnh minh chứng (`evidence`):** yêu cầu phát hiện ít nhất một khuôn mặt, cho phép ảnh nhóm, giữ tỷ lệ khung hình và giới hạn cạnh dài tối đa 1.280 pixel.
- **Nén đầu ra:** mã hóa JPEG và thử điều chỉnh chất lượng/kích thước để dung lượng nhỏ hơn 200.000 byte. Nếu không đạt giới hạn, hệ thống trả lỗi thay vì báo thành công.
- **Xử lý hàng loạt:** nhận nhiều ảnh, tự phân loại theo tiền tố tên tệp (`idcard_`, `id_card_`, `evidence_`), lập bảng kết quả, tính Mean/Median/P95/P99 và throughput, tạo ba biểu đồ.
- **Lưu trữ:** RustFS lưu ảnh gốc ở bucket `raw-images`, ảnh chuẩn hóa thành công ở `normalized-images`.
- **Theo dõi:** SQL Server lưu nhật ký các lần xử lý trong `dbo.ImageJobs`; giao diện hỗ trợ lọc và đối chiếu ảnh gốc/ảnh chuẩn hóa theo JobID.

## 2. Kiến trúc prototype hiện tại

```text
Trình duyệt
    │
    ▼
Streamlit (cổng 8501)
    │ HTTP
    ▼
FastAPI (cổng 8000)
    │
    ├── Image Core: Pillow + OpenCV YuNet
    ├── RustFS: raw-images / normalized-images
    └── SQL Server: ImageNormDB.dbo.ImageJobs
```

Backend gọi `process_image()` đồng bộ trong yêu cầu API, sau đó ghi object vào RustFS và ghi job log vào SQL Server. Đây **không phải** luồng S3 event → Lambda → SQS đang chạy trên AWS.

## 3. Công nghệ

| Thành phần | Công nghệ |
|---|---|
| Giao diện | Streamlit |
| API | FastAPI, Uvicorn |
| Xử lý ảnh | Pillow, NumPy |
| Phát hiện khuôn mặt | OpenCV FaceDetectorYN + mô hình YuNet ONNX |
| Object storage | RustFS, giao tiếp qua API tương thích S3 bằng Python MinIO client |
| Cơ sở dữ liệu | Microsoft SQL Server, kết nối qua pyodbc |
| Kiểm thử | pytest |
| Biểu đồ | Matplotlib, pandas |

## 4. Yêu cầu môi trường

- Windows 10/11 hoặc môi trường tương đương có thể cài các gói trong `requirements.txt`.
- Python 3.14 (phiên bản đã được kiểm tra trong môi trường phát triển của nhóm).
- RustFS đang chạy và có endpoint S3-compatible truy cập được từ máy chạy backend.
- Microsoft SQL Server đang chạy; cài Microsoft ODBC Driver 17 hoặc 18 tương thích với `pyodbc`.
- Mô hình `models/face_detection_yunet_2023mar.onnx` có trong repository.

## 5. Cài đặt trên Windows

Mở PowerShell tại thư mục vừa clone repository:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Trong `.env`, sửa `SQL_SERVER` thành đúng tên instance hiển thị trong SSMS trên máy đang chạy demo. Cập nhật `SQL_DATABASE`, `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY` và `MINIO_SECURE` khớp với cấu hình SQL Server/RustFS của máy. Không commit `.env` thật lên GitHub.

Backend dùng Windows Authentication để kết nối SQL Server. Tài khoản Windows chạy backend cần có quyền phù hợp trên database; nếu quyền không cho phép tự tạo database/bảng, hãy tạo trước `ImageNormDB` và cấp quyền cho tài khoản.

## 6. Khởi chạy

Mở **PowerShell thứ nhất** tại thư mục repository:

```powershell
.\.venv\Scripts\Activate.ps1
py -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Kiểm tra API:

- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/v1/health

Trước khi demo, cần thấy `api: ok`, `minio: ok`, `sql_server: ok` và `yunet_model: true`.

Mở **PowerShell thứ hai** tại thư mục repository:

```powershell
.\.venv\Scripts\Activate.ps1
py -m streamlit run frontend/app.py --server.port 8501
```

Mở giao diện tại http://localhost:8501.

## 7. Các API chính

| Phương thức | Endpoint | Mục đích |
|---|---|---|
| `GET` | `/api/v1/health` | Kiểm tra API, RustFS, SQL Server và model YuNet |
| `POST` | `/api/v1/normalize` | Nhận và chuẩn hóa một ảnh; trường `image_type` là `id_card` hoặc `evidence` |
| `GET` | `/api/v1/jobs` | Lấy danh sách lịch sử xử lý |
| `GET` | `/api/v1/storage/{bucket}/{object_path}` | Truy xuất ảnh đã lưu trong bucket hợp lệ |

## 8. Hướng dẫn demo giao diện

1. **Tab 1 – Chuẩn hóa ảnh đơn lẻ:** chọn loại ảnh, tải ảnh lên, xem ảnh gốc/đầu ra, số khuôn mặt, kích thước, dung lượng và thời gian xử lý. Có thể thử ảnh không đạt để xem mã từ chối.
2. **Tab 2 – Xử lý hàng loạt & Bộ mẫu Demo:** chọn nhiều ảnh từ máy tính hoặc quét `data/samples/`; kiểm tra bảng phân loại; chạy lô; xem năm ô tổng quan, Mean/Median/P95/P99, bảng kết quả và ba biểu đồ.
3. **Tab 3 – Lịch sử lưu trữ & Thống kê SQL Server:** làm mới dữ liệu, lọc theo trạng thái/loại ảnh, chọn JobID thành công để đối chiếu ảnh ở `raw-images` và `normalized-images`; có thể chọn job bị từ chối để xem trạng thái và lý do.

Thông số chi phí AWS trên Tab 2 là **ước tính ngoại suy** từ số đo cục bộ và giả định giá dịch vụ; không phải chi phí thực tế hay số đo trên AWS.

Hướng dẫn thao tác chi tiết: [`docs/DEMO_GUIDE.md`](docs/DEMO_GUIDE.md).

## 9. Ảnh mẫu và quyền sử dụng

- Repository giữ ảnh tổng hợp không có người tại `data/demo/no_face_synthetic.png` để kiểm thử nhánh không phát hiện khuôn mặt.
- Các ảnh người thật lấy từ Pexels **đã được gỡ khỏi snapshot hiện tại của repository**. Điều khoản Pexels cho phép sử dụng ảnh miễn phí nhưng hạn chế phân phối nội dung nguyên bản như tệp độc lập. Metadata nguồn/tác giả/trang ảnh/giấy phép được lưu tại [`data/samples/sources.csv`](data/samples/sources.csv); hướng dẫn nằm trong [`data/samples/README.md`](data/samples/README.md).
- Các commit cũ trước lần dọn dẹp này vẫn có thể chứa ảnh Pexels trong Git history. Lịch sử chưa được viết lại/force-push trong thay đổi này để tránh làm gián đoạn clone và nhánh của thành viên; nếu giảng viên yêu cầu xóa hoàn toàn cả lịch sử, nhóm cần thống nhất riêng việc rewrite toàn bộ refs và yêu cầu các thành viên clone lại.
- Để demo với ảnh người thật, người dùng tự chuẩn bị ảnh mà mình có quyền sử dụng và quyền riêng tư/đồng ý cần thiết, đặt cục bộ vào `data/samples/`. Thư mục ảnh này được `.gitignore` loại khỏi commit.
- `data/labels.csv` là metadata/nhãn của bộ ảnh mẫu từng được dùng cục bộ; các ảnh tương ứng không được đóng gói trong repository. Chỉ chạy `scripts/audit_dataset.py` sau khi đã có đầy đủ ảnh hợp lệ và nhãn tương ứng.
- Ảnh demo không được dùng làm tập huấn luyện/đánh giá mô hình hoặc để tuyên bố Precision/Recall/F1. YuNet chỉ phát hiện khuôn mặt, không nhận diện danh tính.

## 10. Kiểm thử tự động

Cài dependencies rồi chạy toàn bộ test:

```powershell
py -m pytest -q
```

Repository hiện có **19 test** bao phủ xác thực ảnh, xử lý hai loại ảnh, EXIF, YuNet, từ chối trường hợp không có khuôn mặt, thống kê batch, tạo biểu đồ và kiểm soát việc không đánh giá F1 trên split demo. Các bài test được thiết kế tự tạo dữ liệu ảnh tổng hợp hoặc dùng detector giả lập ở những nơi không cần ảnh người thật.

GitHub Actions workflow tại [`.github/workflows/tests.yml`](.github/workflows/tests.yml) tự động cài dependencies và chạy `pytest` trên mỗi lần push, pull request hoặc chạy thủ công.

## 11. Cấu trúc thư mục

```text
backend/             FastAPI, kết nối SQL Server và RustFS
frontend/            Streamlit UI và batch analytics
image_core/          Xác thực, YuNet và thuật toán chuẩn hóa ảnh
models/              Mô hình YuNet ONNX và giấy phép
data/demo/           Ảnh tổng hợp kiểm thử
data/samples/        Thư mục ảnh mẫu cục bộ (không commit ảnh người thật)
scripts/             CLI, audit, đánh giá và tạo biểu đồ
tests/               19 bài kiểm thử tự động
docs/                Hướng dẫn demo, thuật toán, hợp đồng và phân công
reports_and_charts/  Biểu đồ pilot và giả định mô hình chi phí
```

## 12. Đóng góp thành viên

Phạm vi công việc và hình thức bàn giao của ba thành viên được ghi tại [`docs/TEAM_CONTRIBUTIONS.md`](docs/TEAM_CONTRIBUTIONS.md). Phần Trần Anh Dũng được ghi nhận là bàn giao qua tài liệu/tệp kết quả riêng, không có commit cá nhân trong lịch sử repository.
