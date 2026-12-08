# Hướng dẫn demo toàn bộ prototype Student Image

## 1. Sản phẩm người xem sẽ thấy

- Streamlit frontend: ba tab xử lý ảnh đơn, xử lý hàng loạt/biểu đồ, lịch sử xử lý.
- FastAPI backend: nhận ảnh qua `POST /api/v1/normalize`.
- Image core: kiểm tra định dạng, áp dụng EXIF, phát hiện khuôn mặt YuNet cho ảnh thẻ, crop 3:4 600×800, resize ảnh minh chứng, nén JPEG dưới 200.000 bytes.
- MinIO: S3-compatible local object storage, lưu `raw-images` và `normalized-images`.
- SQL Server: lưu job history trong `dbo.ImageJobs`.
- Reports: ba PNG biểu đồ pilot local và mô hình chi phí AWS.

**Giới hạn kiến trúc hiện tại:** luồng trong repo là frontend → FastAPI → `process_image()` chạy đồng bộ → MinIO → SQL Server. Repo hiện chưa có Lambda function nhận S3 event, SQS/Step Functions hoặc triển khai AWS thực tế. MinIO là storage tương thích S3 chạy local, không phải AWS S3. Vì vậy không trình bày prototype local như một hệ thống event-driven Serverless đã deploy trên AWS.

## 2. Chuẩn bị lần đầu

Mở PowerShell tại thư mục repo:

```powershell
cd D:\NCKH_StudentImage_Tai
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Trong `.env`, sửa `SQL_SERVER` thành đúng tên instance SQL Server có thể truy cập từ máy đang demo (dùng đúng giá trị trong ô Server name của SSMS). Code đang dùng Windows Authentication (`Trusted_Connection=yes`), nên tài khoản Windows chạy backend phải được SQL Server cấp quyền tạo database/bảng hoặc database/bảng phải được tạo trước. Giữ `SQL_DATABASE=ImageNormDB`.

Khởi chạy Docker Desktop và đợi Docker Engine hoạt động. Sau đó tạo MinIO local (chỉ dùng credential mẫu này cho demo local):

```powershell
docker run -d --name studentimage-minio --restart unless-stopped `
  -p 9000:9000 -p 9001:9001 `
  -e MINIO_ROOT_USER=admin `
  -e MINIO_ROOT_PASSWORD=ChangeThisLocalOnly123! `
  -v studentimage_minio_data:/data `
  quay.io/minio/minio server /data --console-address ":9001"
```

Đặt trong `.env` các giá trị MinIO trùng với container trên:

```dotenv
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=admin
MINIO_SECRET_KEY=ChangeThisLocalOnly123!
MINIO_SECURE=false
```

Nếu container đã được tạo trước đó, dùng `docker start studentimage-minio` thay vì chạy lại lệnh `docker run`.

## 3. Khởi chạy — cần ba cửa sổ PowerShell

**Cửa sổ 1 — Backend:**

```powershell
cd D:\NCKH_StudentImage_Tai
.\.venv\Scripts\Activate.ps1
py -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000/docs`, gọi `GET /api/v1/health`. Trước khi demo, cần thấy `minio=ok`, `sql_server=ok`, `yunet_model=true`.

**Cửa sổ 2 — Streamlit:**

```powershell
cd D:\NCKH_StudentImage_Tai
.\.venv\Scripts\Activate.ps1
py -m streamlit run frontend/app.py --server.port 8501
```

Mở `http://localhost:8501`.

**Cửa sổ 3 — kiểm thử nhanh (tùy chọn):**

```powershell
cd D:\NCKH_StudentImage_Tai
.\.venv\Scripts\Activate.ps1
py -m pytest -q
```

## 4. Kịch bản demo khuyến nghị

### Tab 1 — xử lý ảnh đơn lẻ

1. Chọn `Ảnh thẻ sinh viên (id_card)`; giao diện sẽ nhắc nếu tiền tố tên tệp `idcard_...` không khớp loại đang chọn.
2. Upload `data/samples/idcard_01.jpg` và bấm `Thực hiện chuẩn hóa`.
3. Chỉ vào ảnh gốc/kết quả, số mặt, kích thước 600×800, JPEG dưới 200 KB, thời gian xử lý và đường dẫn raw/normalized trên MinIO.
4. Upload `data/samples/idcard_negative_group.jpg`. Kết quả mong đợi là `FACE_COUNT_INVALID`; ảnh thẻ nhiều mặt bị từ chối và không có ảnh normalized.
5. Chuyển sang `Ảnh minh chứng hoạt động (evidence)`, upload `data/samples/evidence_01.jpg`. Chỉ ra YuNet phát hiện ít nhất một người (có thể nhiều người), ảnh giữ tỷ lệ và cạnh dài không quá 1280 px, không crop theo khuôn mặt.
6. Thử upload `data/demo/no_face_synthetic.png` ở chế độ evidence. Kết quả mong đợi là `FACE_NOT_FOUND`, không tạo ảnh chuẩn hóa.

### Tab 2 — batch và benchmark

1. Chọn `Chọn nhiều tệp từ máy tính` hoặc `Quét thư mục cục bộ data/samples/`.
2. Với upload thủ công, tên `idcard_...`/`evidence_...` được tự phân loại; file tên không rõ dùng loại mặc định đã chọn. Xem bảng preview để xác nhận phân loại trước khi chạy.
3. Bấm `Chạy chuẩn hóa và tạo 3 biểu đồ`.
4. Chỉ vào tổng số ảnh, số đạt, số bị từ chối, lỗi API và độ trễ Mean/Median/P95/P99.
5. Ba biểu đồ được sinh từ chính lô vừa chạy: thời gian xử lý từng ảnh; throughput toàn lô/theo loại ảnh; chi phí AWS ước tính trên 1.000 ảnh dựa vào thời gian và dung lượng đo từ lô hiện tại. Có thể tải từng PNG và CSV kết quả.
6. Nếu thay đổi danh sách ảnh, ứng dụng không hiển thị biểu đồ cũ như kết quả của lô mới; phải chạy lại lô để sinh biểu đồ tương ứng.
7. Mục `Biểu đồ pilot tham chiếu...` là ba biểu đồ tổng hợp của bộ ảnh mẫu 20 ảnh, tách riêng với ba biểu đồ động của lô upload.

### Tab 3 — lịch sử và lưu trữ

1. Bấm `Làm mới dữ liệu từ SQL Server`.
2. Chỉ vào các job `COMPLETED` và `REJECTED`, độ trễ và bộ lọc.
3. Chọn một JobID thành công để đối chiếu ảnh gốc trong bucket `raw-images` và ảnh chuẩn hóa trong `normalized-images`.
4. Chọn JobID bị từ chối để chỉ ra status code, message và việc không có ảnh normalized.
5. Thử nút xuất CSV nhật ký SQL.

## 5. Ảnh dùng khi demo

- Ảnh thẻ thành công đã kiểm tra trong pilot: `idcard_01.jpg`.
- Ảnh thẻ nhiều khuôn mặt để minh họa từ chối: `idcard_negative_group.jpg`.
- Ảnh minh chứng thành công: `evidence_01.jpg`.
- Toàn bộ bộ demo: 20 ảnh stock Pexels, không phải ảnh sinh viên TDMU.

## 6. Checklist trước khi trình bày

- Docker Engine đang chạy; MinIO console mở được tại `http://localhost:9001`.
- SQL Server instance đúng trong `.env`; ODBC Driver 17/18 đã cài; Windows account có quyền cần thiết.
- YuNet ONNX tồn tại trong `models/`.
- `GET /api/v1/health` báo MinIO, SQL Server và model đều sẵn sàng.
- Backend chạy ở cổng 8000; Streamlit ở cổng 8501.
- Tab 1 xử lý được một ảnh thẻ, một ảnh bị từ chối và một ảnh minh chứng.
- Tab 2 thấy 20 ảnh cùng ba biểu đồ PNG.
- Tab 3 có lịch sử và tải được ảnh từ MinIO.

Nếu chưa kết nối được MinIO hoặc SQL Server thì không demo Tab 1 theo luồng tích hợp vì endpoint cần cả lưu trữ và ghi log. Có thể dùng CLI hoặc `examples/streamlit_integration.py` để minh họa riêng image core, nhưng phải nói đó là demo thuật toán rút gọn, không phải toàn bộ hệ thống.
