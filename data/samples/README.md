# Dữ liệu ảnh mẫu nghiên cứu

Thư mục này dành cho bộ 300 ảnh mẫu được nhóm cho phép sử dụng. Hiện thư mục chưa có ảnh.

## Trước khi thêm ảnh

1. Chỉ dùng ảnh từ nguồn có quyền sử dụng phù hợp; không thu thập ảnh sinh viên riêng tư hoặc tải ảnh lên dịch vụ công khai khi chưa có sự cho phép.
2. Ẩn danh dữ liệu nhận dạng không cần thiết theo phạm vi nghiên cứu và quy định của nhóm/giảng viên.
3. Tách ảnh nghiên cứu khỏi `data/demo/`. Ảnh synthetic chỉ để demo không được đưa vào tập đánh giá.
4. Đặt tên file ổn định, không trùng nhau; giữ cấu trúc thư mục con nếu cần.
5. Tạo hàng nhãn trống bằng `py .\scripts\create_labels_template.py`, sau đó điền nhãn chuẩn đã được người kiểm tra xác minh.

## Quy ước labels.csv

- `filename`: đường dẫn tương đối từ `data/samples/`.
- `image_type`: `id_card` hoặc `evidence`.
- `split`: `train`, `validation` hoặc `test`.
- `face_count`: số khuôn mặt được người gán nhãn xác nhận; không lấy từ dự đoán của YuNet.
- `label`: với ảnh thẻ, `valid` nếu có đúng 1 khuôn mặt; nếu không thì `invalid`.
- `notes`: ghi chú chất lượng ảnh, xoay, mờ, ngược sáng hoặc lỗi đặc biệt.

Chỉ tính Precision/Recall/F1 trên ảnh thẻ có nhãn chuẩn hợp lệ trong split `test`.

