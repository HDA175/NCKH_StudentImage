# Trạng thái dữ liệu benchmark

Đến ngày 08/12/2026, đã kiểm tra hai checkout `D:/NCKH_StudentImage` và `D:/NCKH_StudentImage_Tai`, gồm toàn bộ CSV dưới repo. Chưa tìm thấy hai file CSV benchmark thực tế của Serverless và Container do Tài bàn giao. Các CSV hiện có là nhãn ảnh, danh mục nguồn và kết quả demo, không phải dữ liệu cloud benchmark.

Các file `local_pipeline_pilot_*.csv` là phép đo local warm-worker trên 20 ảnh demo hiện có, 3 vòng lặp/mức tải 1, 2, 4 worker. Không được ghi nhãn chúng thành Serverless hoặc Container và không dùng để kết luận kiến trúc cloud nào nhanh hơn.

Khi có dữ liệu benchmark thật, dùng schema trong `serverless_benchmark_template.csv` và `container_benchmark_template.csv` (một dòng/ảnh xử lý, có `run_id`, mức tải, thời điểm batch bắt đầu/kết thúc, thời gian xử lý từng ảnh). Sau đó mới có thể tính so sánh Serverless-vs-Container theo từng mức tải.
