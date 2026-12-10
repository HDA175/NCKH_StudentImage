# Ảnh mẫu (thư mục cục bộ, không phân phối ảnh người thật)

Thư mục `data/samples/` là vị trí để người dùng đặt các ảnh đầu vào được phép sử dụng khi demo Tab 1 và Tab 2. Ảnh người thật **không được commit lên repository**; quy tắc này được thực thi bởi `.gitignore`.

## Nguồn ảnh đã tham khảo

`sources.csv` lưu metadata nguồn của bộ ảnh Pexels từng được dùng trong môi trường demo cục bộ: tác giả/contributor (nếu xác định được), trang ảnh, URL tải trực tiếp và trang giấy phép.

Pexels License cho phép sử dụng ảnh miễn phí, không bắt buộc ghi công, nhưng Điều khoản Pexels cấm phân phối nội dung ở dạng tệp độc lập (standalone). Các tệp ảnh Pexels đã được gỡ khỏi snapshot hiện tại của repository; người dùng cần tự lấy từng ảnh từ trang nguồn và tuân thủ giấy phép/điều khoản tại thời điểm sử dụng. Không dùng ảnh Pexels để tạo tập huấn luyện/đánh giá ML/AI hoặc báo cáo Precision/Recall/F1.

Lưu ý: các commit lịch sử trước lần dọn dẹp vẫn có thể chứa một số tệp ảnh này. Lịch sử Git chưa được rewrite trong thay đổi hiện tại để tránh force-push ảnh hưởng clone/nhánh của thành viên.

Nguồn chính thức:

- Pexels License: https://www.pexels.com/license/
- Pexels Terms of Service: https://www.pexels.com/terms-of-service/

## Yêu cầu với ảnh tự bổ sung

1. Chỉ sử dụng ảnh do nhóm tự tạo, ảnh tổng hợp hoặc ảnh mà nhóm có quyền sử dụng và quyền cần thiết đối với người xuất hiện trong ảnh.
2. Ghi nguồn, tác giả, URL trang ảnh, giấy phép và mục đích sử dụng vào `sources.csv` trước khi dùng.
3. Không tải ảnh nhận dạng được sinh viên/cá nhân lên repository công khai nếu chưa có sự cho phép rõ ràng.
4. Đặt ảnh được phép dùng tại `data/samples/` trên máy demo. Ảnh này sẽ không xuất hiện trong commit do `.gitignore`.
5. `labels.csv` là metadata của bộ ảnh mẫu cục bộ trước đây; chỉ chạy `scripts/audit_dataset.py` khi các tệp ảnh tương ứng và nhãn đã được cung cấp đầy đủ.

## Quy ước `labels.csv`

- `filename`: đường dẫn tương đối tính từ `data/samples/`.
- `image_type`: `id_card` hoặc `evidence`.
- `split`: `demo` cho mẫu trình diễn; dữ liệu nghiên cứu phải có quyền sử dụng phù hợp và split riêng.
- `face_count`: số khuôn mặt do người gán nhãn xác nhận độc lập, không lấy từ dự đoán của YuNet.
- `label`: với ảnh thẻ, `valid` khi có đúng một khuôn mặt; ngược lại là `invalid`.
- `notes`: thông tin về chất lượng, góc xoay hoặc trường hợp kiểm thử.
