# THUẬT TOÁN VÀ ĐÁNH GIÁ ẢNH

> Bản nháp nội dung do thành viên Hà Đức Anh phụ trách. Phần mô tả thuật toán phản ánh mã nguồn hiện tại. Các kết quả định lượng phải được cập nhật sau khi nhóm có bộ ảnh được phép sử dụng và nhãn chuẩn đã kiểm tra; không sử dụng các lần smoke-test kỹ thuật làm kết quả nghiên cứu.

## 1. Mục tiêu của mô-đun

Mô-đun `image_core` tiếp nhận dữ liệu ảnh dưới dạng bytes và loại ảnh do phía gọi chỉ định. Hệ thống kiểm tra tính hợp lệ của tệp, áp dụng thông tin hướng xoay EXIF, sau đó chuẩn hóa theo loại ảnh. Ảnh thẻ được kiểm tra điều kiện có đúng một khuôn mặt trước khi crop theo tỷ lệ 3:4. Ảnh minh chứng phải có ít nhất một khuôn mặt (có thể có nhiều người), được giữ nguyên tỷ lệ khung hình và giới hạn cạnh dài tối đa 1280 pixel. Ảnh đầu ra được mã hóa JPEG và nén xuống dưới 200.000 bytes.

## 2. Luồng xử lý tổng quát

1. Tiếp nhận `image_bytes` và `image_type`.
2. Kiểm tra dữ liệu đầu vào là bytes, không rỗng, không vượt quá 20 MB.
3. Đọc nội dung thực tế của tệp bằng Pillow; chỉ chấp nhận JPEG/JPG hoặc PNG. Kiểm tra kích thước ảnh và giới hạn số điểm ảnh để tránh xử lý tệp bất thường.
4. Dùng `ImageOps.exif_transpose` áp dụng hướng xoay được lưu trong EXIF. Riêng ảnh thẻ không có EXIF hoặc pixel đã bị xoay sẵn, nếu YuNet không phát hiện khuôn mặt ở hướng hiện tại thì thử thêm các hướng xoay 90°, 180° và 270°, chọn phương án có số khuôn mặt phát hiện được cao nhất và confidence tốt nhất.
5. Phân nhánh xử lý theo `image_type`.
6. Mã hóa JPEG, giảm chất lượng và/hoặc kích thước đến khi ảnh nhỏ hơn 200.000 bytes.
7. Trả về trạng thái, ảnh đầu ra, định dạng, kích thước, dung lượng, thông tin khuôn mặt và thời gian xử lý.

## 3. Chuẩn hóa ảnh thẻ

Với `image_type = id_card`, mô-đun sử dụng YuNet thông qua API `FaceDetectorYN` của OpenCV để phát hiện khuôn mặt. Ngưỡng confidence hiện đặt ở 0,70. Để giảm độ trễ với ảnh độ phân giải cao, ảnh được thu nhỏ tối đa 1920 pixel ở cạnh dài nhất khi đưa vào YuNet; bounding box được quy đổi ngược về tọa độ ảnh gốc để crop. Phiên model YuNet được cache trong worker để tránh khởi tạo ONNX mỗi lần xử lý. Nếu ảnh đầu vào nằm ngang, mô-đun thử các hướng xoay vuông góc ngay cả khi hướng ban đầu có phát hiện; hệ thống ưu tiên hướng dọc sau khi so sánh số khuôn mặt và confidence để tránh giữ nhầm phát hiện yếu trên ảnh xoay sai. Nếu không phát hiện khuôn mặt, mô-đun cũng thử lại các hướng 90°, 180° và 270°. Nếu sau bước này không phát hiện đúng một khuôn mặt, hệ thống trả về trạng thái không đạt và không tạo ảnh thẻ chuẩn hóa. Nếu phát hiện đúng một khuôn mặt, hệ thống xác định vùng crop theo tâm và kích thước khuôn mặt, tạo khung chân dung tỷ lệ 3:4, sau đó resize về 600×800 pixel.

Quy tắc này nhằm mô phỏng bước kiểm tra ảnh thẻ sinh viên trong bản demo. YuNet chỉ thực hiện phát hiện khuôn mặt, không nhận diện danh tính và không xác minh người trong ảnh là sinh viên nào.

## 4. Chuẩn hóa ảnh minh chứng

Với `image_type = evidence`, hệ thống yêu cầu YuNet phát hiện ít nhất một khuôn mặt; cho phép nhiều khuôn mặt vì ảnh minh chứng hoạt động có thể là ảnh nhóm. Nhánh này dùng ngưỡng confidence 0,50 (thấp hơn ngưỡng 0,70 của ảnh thẻ) để tăng khả năng nhận diện người ở xa. Nếu không phát hiện khuôn mặt, hệ thống trả `FACE_NOT_FOUND` và không tạo ảnh chuẩn hóa. Khi hợp lệ, ảnh được giữ nguyên tỷ lệ chiều rộng/chiều cao. Nếu cạnh dài vượt quá 1280 pixel, ảnh được thu nhỏ sao cho cạnh dài bằng tối đa 1280 pixel; ảnh nhỏ hơn giới hạn không bị phóng to. Nhánh evidence không crop theo bounding box khuôn mặt.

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

Khi nhóm có bộ dữ liệu nghiên cứu được cấp phép và nhãn chuẩn độc lập, có thể đánh giá bài toán phân loại ảnh thẻ đạt/không đạt điều kiện có đúng một khuôn mặt:

- Nhãn chuẩn `valid`: người gán nhãn xác nhận ảnh có đúng một khuôn mặt.
- Nhãn chuẩn `invalid`: người gán nhãn xác nhận ảnh không có khuôn mặt hoặc có từ hai khuôn mặt trở lên.
- Dự đoán của mô hình `valid`: YuNet phát hiện đúng một khuôn mặt.
- Dự đoán của mô hình `invalid`: YuNet phát hiện số khuôn mặt khác một.

Từ nhãn chuẩn và dự đoán, lập ma trận nhầm lẫn gồm TP, FP, FN và TN. Với lớp dương là `valid`, tính:

- Precision = TP / (TP + FP)
- Recall = TP / (TP + FN)
- F1-score = 2 × Precision × Recall / (Precision + Recall)

Chỉ sử dụng tập `test` của bộ dữ liệu được phép dùng cho đánh giá để báo cáo kết quả. Nhãn `face_count` phải được kiểm tra độc lập qua nội dung ảnh; không lấy kết quả của chính YuNet làm nhãn chuẩn. Script `scripts/evaluate_dataset.py` tính các chỉ số và lưu dự đoán. Script cố ý từ chối split `demo` để không dùng ảnh Pexels làm benchmark ML/AI.

Lưu ý: các chỉ số này đo khả năng phân loại điều kiện “đúng một khuôn mặt” của ảnh thẻ trong bộ dữ liệu đang dùng; chúng không đánh giá độ chính xác tọa độ bounding box hoặc nhận diện danh tính.

## 8. Kết quả kiểm thử mã nguồn hiện tại

- Kiểm thử tự động: **14 test passed** sau khi bổ sung kiểm tra khuôn mặt tối thiểu cho ảnh minh chứng.
- Smoke-test ảnh kỹ thuật có một khuôn mặt: YuNet phát hiện 1 khuôn mặt; pipeline tạo ảnh 600×800 pixel với dung lượng 103.318 bytes.
- Smoke-test ảnh mẫu nhiều người từ thư mục ví dụ của OpenCV: YuNet phát hiện 58 khuôn mặt; pipeline từ chối ảnh thẻ theo điều kiện không đúng một khuôn mặt.
- Kiểm thử ảnh demo bị xoay ngang nhưng không có EXIF: lần phát hiện đầu tiên không thấy mặt; sau khi thử các hướng xoay, hệ thống tự hiệu chỉnh 270°, phát hiện 1 khuôn mặt và chuẩn hóa thành ảnh 600×800 pixel.
- Trong 20 ảnh stock dùng để trình diễn pipeline, hai ảnh nhóm được đưa vào nhánh `id_card`; YuNet lần lượt phát hiện 4 và 3 khuôn mặt và từ chối cả hai. Mười ảnh đơn là tình huống thử crop ảnh thẻ; tám ảnh còn lại được xử lý qua nhánh `evidence`. Đây là các lần chạy minh họa chức năng, không phải phép đo hiệu năng mô hình.
- Kiểm thử ảnh cảnh trường học tổng hợp không có người: YuNet không phát hiện khuôn mặt và pipeline từ chối ảnh thẻ. Ảnh tổng hợp này chỉ phục vụ kiểm thử, không thuộc bộ dữ liệu nghiên cứu.
- Kiểm thử ảnh không có người trong nhánh evidence: hệ thống trả `FACE_NOT_FOUND`, không tạo ảnh đầu ra. Ảnh minh chứng nhóm có nhiều khuôn mặt vẫn được chấp nhận nếu YuNet phát hiện ít nhất một khuôn mặt.

Các smoke-test trên chỉ xác nhận luồng phần mềm hoạt động. Chúng không thay thế đánh giá trên bộ dữ liệu nghiên cứu của nhóm.

## 9. Bộ demo 20 ảnh và giới hạn đánh giá

Thư mục `data/samples/` có 20 ảnh stock Pexels phục vụ minh họa luồng xử lý: 10 ảnh chân dung một người, 2 ảnh nhóm (3 và 4 người) để minh họa quy tắc từ chối ảnh thẻ nhiều khuôn mặt, và 8 ảnh hoạt động/lớp học để minh họa nhánh `evidence`. Tất cả được đánh dấu `split=demo` trong `data/labels.csv`; nguồn, tác giả và đường dẫn tải được ghi trong `data/samples/sources.csv`.

Không báo cáo Precision/Recall/F1 từ bộ ảnh Pexels này. Pexels cho phép tải và sử dụng ảnh miễn phí, không bắt buộc ghi công; tuy nhiên điều khoản Pexels có các hạn chế về việc biên soạn nội dung thành bộ dữ liệu ML/AI khi chưa có quyền phù hợp. Do đó, gói này chỉ phục vụ minh họa trực quan ảnh trước/sau và chức năng chuẩn hóa, không phải tập benchmark.

Khi nhóm có dữ liệu được phép sử dụng để đánh giá mô hình, cần tách riêng ảnh nghiên cứu, xây dựng nhãn chuẩn độc lập và mới dùng script đánh giá trên split `test`. YuNet bỏ sót một số ảnh chân dung khó trong các lần chạy minh họa; cần đo lại trên tập dữ liệu phù hợp trước khi kết luận hiệu năng.

