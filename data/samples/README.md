# Bộ ảnh demo 20 mẫu (Pexels)

Thư mục hiện có 20 ảnh stock lấy từ Pexels để demo pipeline: 10 ảnh một người, 2 ảnh nhóm được đưa vào nhánh `id_card` để minh họa từ chối ảnh nhiều mặt và 8 ảnh hoạt động dùng nhánh `evidence`. Danh sách nguồn/tác giả/URL/giấy phép nằm ở `sources.csv`.

Các ảnh này **không phải ảnh sinh viên TDMU** và chỉ dùng để minh họa giao diện/luồng chuẩn hóa, không dùng làm căn cứ kết luận hiệu năng nghiên cứu hoặc khả năng nhận diện danh tính. Theo điều khoản Pexels, không biên soạn ảnh thành bộ dữ liệu huấn luyện/đánh giá ML/AI nếu chưa có quyền phù hợp.

## Trước khi thêm ảnh

1. Chỉ dùng ảnh từ nguồn có quyền sử dụng phù hợp; không thu thập ảnh sinh viên riêng tư hoặc tải ảnh lên dịch vụ công khai khi chưa có sự cho phép.
2. Ảnh Pexels hiện được ghi URL và tác giả trong `sources.csv`; trang giấy phép Pexels quy định ảnh được dùng miễn phí, không bắt buộc attribution nhưng khuyến khích ghi công.
3. Không đưa ảnh stock demo vào tập dữ liệu nghiên cứu sinh viên.
4. Không commit ảnh chân dung/ảnh nhóm lên GitHub công khai; hiện `.gitignore` giữ ảnh mẫu ngoài Git.

## Quy ước labels.csv

- `filename`: đường dẫn tương đối từ `data/samples/`.
- `image_type`: `id_card` hoặc `evidence`.
- `split`: `demo` cho 20 ảnh Pexels này; `train`, `validation` hoặc `test` chỉ dành cho dataset nghiên cứu có quyền sử dụng phù hợp.
- `face_count`: số khuôn mặt được người gán nhãn xác nhận; không lấy từ dự đoán của YuNet.
- `label`: với ảnh thẻ, `valid` nếu có đúng 1 khuôn mặt; nếu không thì `invalid`.
- `notes`: ghi chú chất lượng ảnh, xoay, mờ, ngược sáng hoặc lỗi đặc biệt.

Chỉ tính Precision/Recall/F1 trên ảnh thẻ có nhãn chuẩn hợp lệ trong split `test`.

