# THUẬT TOÁN VÀ ĐÁNH GIÁ ẢNH

> Bản nháp nội dung do thành viên Hà Đức Anh phụ trách. Phần mô tả thuật toán phản ánh mã nguồn hiện tại. Các kết quả định lượng phải được cập nhật sau khi nhóm có bộ ảnh được phép sử dụng và nhãn chuẩn đã kiểm tra; không sử dụng các lần smoke-test kỹ thuật làm kết quả nghiên cứu.

## 1. Mục tiêu của mô-đun

Mô-đun `image_core` tiếp nhận dữ liệu ảnh dưới dạng bytes và loại ảnh do phía gọi chỉ định. Hệ thống kiểm tra tính hợp lệ của tệp, áp dụng thông tin hướng xoay EXIF, sau đó chuẩn hóa theo loại ảnh. Ảnh thẻ được kiểm tra điều kiện có đúng một khuôn mặt trước khi crop theo tỷ lệ 3:4. Ảnh minh chứng được giữ nguyên tỷ lệ khung hình và giới hạn cạnh dài tối đa 1280 pixel. Ảnh đầu ra được mã hóa JPEG và nén xuống dưới 200.000 bytes.

## 2. Luồng xử lý tổng quát

1. Tiếp nhận `image_bytes` và `image_type`.
2. Kiểm tra dữ liệu đầu vào là bytes, không rỗng, không vượt quá 20 MB.
3. Đọc nội dung thực tế của tệp bằng Pillow; chỉ chấp nhận JPEG/JPG hoặc PNG. Kiểm tra kích thước ảnh và giới hạn số điểm ảnh để tránh xử lý tệp bất thường.
4. Dùng `ImageOps.exif_transpose` áp dụng hướng xoay được lưu trong EXIF. Riêng ảnh thẻ không có EXIF hoặc pixel đã bị xoay sẵn, nếu YuNet không phát hiện khuôn mặt ở hướng hiện tại thì thử thêm các hướng xoay 90°, 180° và 270°, chọn phương án có số khuôn mặt phát hiện được cao nhất và confidence tốt nhất.
5. Phân nhánh xử lý theo `image_type`.
6. Mã hóa JPEG, giảm chất lượng và/hoặc kích thước đến khi ảnh nhỏ hơn 200.000 bytes.
7. Trả về trạng thái, ảnh đầu ra, định dạng, kích thước, dung lượng, thông tin khuôn mặt và thời gian xử lý.

## 3. Chuẩn hóa ảnh thẻ

Với `image_type = id_card`, mô-đun sử dụng YuNet thông qua API `FaceDetectorYN` của OpenCV để phát hiện khuôn mặt. Ngưỡng confidence hiện đặt ở 0,80. Nếu không phát hiện khuôn mặt ở hướng hiện tại, mô-đun thử lại ở các hướng xoay vuông góc để khắc phục trường hợp ảnh bị xoay nhưng thiếu EXIF. Nếu sau bước này không phát hiện đúng một khuôn mặt, hệ thống trả về trạng thái không đạt và không tạo ảnh thẻ chuẩn hóa. Nếu phát hiện đúng một khuôn mặt, hệ thống xác định vùng crop theo tâm và kích thước khuôn mặt, tạo khung chân dung tỷ lệ 3:4, sau đó resize về 600×800 pixel.

Quy tắc này nhằm mô phỏng bước kiểm tra ảnh thẻ sinh viên trong bản demo. YuNet chỉ thực hiện phát hiện khuôn mặt, không nhận diện danh tính và không xác minh người trong ảnh là sinh viên nào.

## 4. Chuẩn hóa ảnh minh chứng

Với `image_type = evidence`, hệ thống không yêu cầu ảnh phải có khuôn mặt. Ảnh được giữ nguyên tỷ lệ chiều rộng/chiều cao. Nếu cạnh dài vượt quá 1280 pixel, ảnh được thu nhỏ sao cho cạnh dài bằng tối đa 1280 pixel; ảnh nhỏ hơn giới hạn không bị phóng to.

## 5. Nén và định dạng đầu ra

Ảnh sau xử lý được chuyển về RGB và mã hóa thành JPEG. Bộ nén thử các mức chất lượng từ 90 xuống 35. Nếu vẫn vượt giới hạn, ảnh được giảm kích thước theo từng bước 10% và thử nén lại. Nếu không thể đạt giới hạn khi kích thước đã chạm ngưỡng tối thiểu, mô-đun trả về lỗi `COMPRESSION_FAILED` thay vì thông báo thành công không chính xác.

Giới hạn hiện được cấu hình là nhỏ hơn 200.000 bytes. Đây là cách diễn giải định lượng của yêu cầu nén dưới 200 KB trong bản phân công.

## 6. Giao diện hàm và dữ liệu trả về

Hàm công khai:

```python
process_image(image_bytes, image_type)
```

`image_type` nhận `id_card`/`anh_the` hoặc `evidence`/`minh_chung`. Kết quả trả về là dictionary thống nhất gồm các trường chính: `success`, `code`, `message`, `image_bytes`, `format`, `width`, `height`, `size_bytes`, `original_size_bytes`, `face_count`, `faces` và `processing_ms`.

Mô-đun không tự ghi ảnh tải lên xuống đĩa. Việc lưu ảnh gốc, ảnh kết quả và thông tin xử lý thuộc phần tích hợp hệ thống của thành viên phụ trách máy Host.

## 7. Phương pháp đánh giá Precision, Recall và F1-score

Đối với phạm vi demo hiện tại, bài toán đánh giá được xác định là phân loại ảnh thẻ đạt/không đạt điều kiện có đúng một khuôn mặt:

- Nhãn chuẩn `valid`: người gán nhãn xác nhận ảnh có đúng một khuôn mặt.
- Nhãn chuẩn `invalid`: người gán nhãn xác nhận ảnh không có khuôn mặt hoặc có từ hai khuôn mặt trở lên.
- Dự đoán của mô hình `valid`: YuNet phát hiện đúng một khuôn mặt.
- Dự đoán của mô hình `invalid`: YuNet phát hiện số khuôn mặt khác một.

Từ nhãn chuẩn và dự đoán, lập ma trận nhầm lẫn gồm TP, FP, FN và TN. Với lớp dương là `valid`, tính:

- Precision = TP / (TP + FP)
- Recall = TP / (TP + FN)
- F1-score = 2 × Precision × Recall / (Precision + Recall)

Chỉ sử dụng tập `test` để báo cáo kết quả cuối. Nhãn `face_count` trong `data/labels.csv` phải được người gán nhãn kiểm tra thủ công; không lấy kết quả của chính YuNet làm nhãn chuẩn. Script `scripts/evaluate_dataset.py` tạo dự đoán và tính các chỉ số, đồng thời lưu `outputs/predictions.csv`.

Lưu ý: các chỉ số này đo khả năng phân loại điều kiện “đúng một khuôn mặt” của ảnh thẻ trong bộ dữ liệu đang dùng; chúng không đánh giá độ chính xác tọa độ bounding box hoặc nhận diện danh tính.

## 8. Kết quả kiểm thử mã nguồn hiện tại

- Kiểm thử tự động: **10 test passed** trên môi trường Python 3.14.7, Pillow 12.2.0, NumPy 2.4.4 và OpenCV-contrib 4.13.0.92.
- Smoke-test ảnh kỹ thuật có một khuôn mặt: YuNet phát hiện 1 khuôn mặt; pipeline tạo ảnh 600×800 pixel với dung lượng 103.318 bytes.
- Smoke-test ảnh mẫu nhiều người từ thư mục ví dụ của OpenCV: YuNet phát hiện 58 khuôn mặt; pipeline từ chối ảnh thẻ theo điều kiện không đúng một khuôn mặt.
- Kiểm thử ảnh demo bị xoay ngang nhưng không có EXIF: lần phát hiện đầu tiên không thấy mặt; sau khi thử các hướng xoay, hệ thống tự hiệu chỉnh 270°, phát hiện 1 khuôn mặt và chuẩn hóa thành ảnh 600×800 pixel.
- Ảnh minh chứng nhóm hiện có, khi cố ý đưa vào nhánh `id_card`, được YuNet phát hiện 22 khuôn mặt và bị từ chối; cùng ảnh này khi chọn `evidence` được xử lý theo nhánh minh chứng.
- Kiểm thử ảnh cảnh trường học tổng hợp không có người: YuNet không phát hiện khuôn mặt và pipeline từ chối ảnh thẻ. Ảnh tổng hợp này chỉ phục vụ kiểm thử, không thuộc bộ dữ liệu nghiên cứu.

Các smoke-test trên chỉ xác nhận luồng phần mềm hoạt động. Chúng không thay thế đánh giá trên bộ dữ liệu nghiên cứu của nhóm.

## 9. Kết quả đánh giá trên bộ dữ liệu đề tài

Chưa có kết quả để báo cáo tại thời điểm lập bản nháp vì thư mục `data/samples/` chưa có ảnh và `data/labels.csv` mới là file khung. Sau khi thu thập, được phép sử dụng, ẩn danh và gán nhãn bộ ảnh, cần cập nhật:

| Chỉ số | Kết quả trên tập test |
|---|---:|
| Số ảnh test | Chưa có dữ liệu |
| Precision | Chưa có dữ liệu |
| Recall | Chưa có dữ liệu |
| F1-score | Chưa có dữ liệu |
| Mục tiêu F1-score | ≥ 95% |

Không ghi mục tiêu 95% thành kết quả thực tế trước khi chạy đánh giá. Nếu kết quả thực nghiệm thấp hơn mục tiêu, cần báo cáo đúng số liệu và phân tích nguyên nhân.

