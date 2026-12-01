# Trạng thái bàn giao – Hà Đức Anh

Ngày kiểm tra: 01/12/2026.

## Đã chuẩn bị

- `image_core/` gồm validator, face detector YuNet, processor và config.
- Model YuNet ONNX cùng giấy phép và SHA-256.
- `requirements.txt`, `README.md`, CLI xử lý ảnh.
- Công cụ tạo nhãn trống từ thư mục `data/samples/`.
- Công cụ đánh giá Precision/Recall/F1 trên nhãn đã được người gán nhãn xác minh.
- Bộ kiểm thử tự động: 10 test passed tại thời điểm kiểm tra.
- Gallery minh họa và CSV kết quả cho các tình huống demo hiện có.
- Bản nháp thuật toán/đánh giá ảnh và hợp đồng giao tiếp cho thành viên Tài.
- Package bàn giao riêng cho Tài và Dũng trong `handover/`.

## Dữ liệu demo hiện có

- `demo1.png`: ảnh thẻ dọc, YuNet phát hiện 1 khuôn mặt.
- `demo2.jpg`: ảnh thẻ bị xoay ngang, hệ thống tự hiệu chỉnh 270° và phát hiện 1 khuôn mặt.
- `evidence.jpg`: ảnh minh chứng hoạt động nhóm, giữ tỷ lệ và resize cạnh dài về tối đa 1280 px.
- `evidence.jpg` khi cố ý chọn loại `id_card`: YuNet phát hiện 22 khuôn mặt và từ chối, minh họa nhánh nhiều khuôn mặt.
- `no_face_synthetic.png`: ảnh tổng hợp không có người, chỉ dùng kiểm thử nhánh từ chối 0 khuôn mặt; không phải ảnh dữ liệu nghiên cứu.
- `sample.png`: bản gần trùng với `demo2.jpg` sau khi xoay; không tính là ảnh demo độc lập.

Do đó hiện có 3 ảnh thực tế không trùng nhau và 1 ảnh synthetic phục vụ kiểm thử (gallery thể hiện 5 tình huống do ảnh nhóm được chạy ở hai loại luồng). Nếu cho phép ảnh synthetic là một tình huống demo, còn thiếu 6 ảnh độc lập để đủ 10; nếu cả 10 ảnh demo đều phải là ảnh thực tế thì còn thiếu 7 ảnh thực tế khác nhau.

## Các phần chưa thể hoàn tất nếu không có đầu vào của nhóm

1. Bộ 300 ảnh mẫu: thư mục `data/samples/` hiện chưa có ảnh. Cần ảnh từ nguồn được phép sử dụng, sau đó ẩn danh và phân loại.
2. Nhãn dữ liệu: `data/labels.csv` hiện là file khung. Không thể tự suy đoán nhãn chuẩn; người gán nhãn phải xác nhận `face_count`, `label` và split.
3. F1-score thực nghiệm: chưa thể tính vì chưa có tập kiểm thử và nhãn chuẩn. 95% là mục tiêu, không phải kết quả.
4. Đủ 10 ảnh demo: còn thiếu ảnh khác nhau do thư mục hiện chỉ có 3 ảnh thực tế độc lập và 1 ảnh synthetic.
5. Đẩy GitHub: Git đã được cài; repository local đã khởi tạo trên nhánh `main` và có commit `6fd9efc`. Chưa thể tạo/push repository từ tài khoản vì kết nối GitHub chưa được xác nhận; cần chọn repository riêng tư khi có ảnh chân dung/ảnh nhóm.

## Lưu ý dữ liệu và quyền riêng tư

Không đưa ảnh sinh viên hoặc ảnh nhóm lên repository công khai nếu chưa có sự cho phép phù hợp. Ảnh demo và dataset nghiên cứu nên tách biệt; ảnh synthetic không được đưa vào phép đánh giá đại diện cho dữ liệu sinh viên.

