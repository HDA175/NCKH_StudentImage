# Giả định mô hình chi phí AWS trên 1.000 ảnh

## Phạm vi và cảnh báo

Đây là **ước tính kịch bản**, không phải hóa đơn AWS và không phải benchmark cloud. Hai CSV benchmark Serverless/Container do Tài bàn giao chưa có trong hai thư mục dự án được kiểm tra. Độ trễ Lambda được thay bằng mean `processing_ms` đo local (689.210 ms); hiệu năng Lambda thực tế có thể khác đáng kể do cold start, cấu hình CPU, I/O và runtime. Mô hình Container giả định một ECS Fargate task luôn chạy cả tháng; fixed cost được phân bổ cho đúng 1.000 ảnh trong tháng.

## Giả định chính

- Region: Asia Pacific (Singapore) ap-southeast-1.
- Serverless: AWS Lambda x86, 1 GB, 1 invocation/image; dùng local mean latency làm proxy. AWS Lambda tính tiền theo số request và thời lượng × memory (GB-second). Giá list được dùng: $0.00001667/GB-second và $0.20/1M request. [AWS Lambda pricing](https://aws.amazon.com/lambda/pricing/) · [Singapore public-price listing](https://cloudcostcalc.vercel.app/regions/ap-southeast-1)
- Container: ECS AWS Fargate Linux x86, 0.25 vCPU + 0.5 GB, chạy liên tục 730 giờ/tháng. Cấu hình này nằm trong dải cấu hình hỗ trợ của Fargate; AWS tính theo vCPU, RAM và thời gian Task chạy. Giá Singapore dùng: $0.05056/vCPU-hour và $0.00553/GB-hour. [AWS Fargate pricing/configuration](https://aws.amazon.com/fargate/pricing/) · [Singapore Fargate rate listing](https://instances.usage.ai/fargate?region=ap-southeast-1)
- S3 Standard: 1 PUT ảnh gốc + 1 GET ảnh gốc cho mỗi ảnh; 1 PUT ảnh chuẩn hóa khi pipeline thành công. Tỷ lệ thành công quan sát trên 20 ảnh demo là 85%. Giữ ảnh gốc và ảnh đầu ra thành công một tháng. Giá lưu trữ $0.025/GB-month; request PUT $0.005/1.000 và GET $0.0004/1.000. [Singapore S3 list price](https://cloudcostcalc.vercel.app/regions/ap-southeast-1) · [S3 request price reference](https://cloudtier.io/storage/aws/aws-s3-standard/)
- Kích thước trung bình quan sát: ảnh gốc 2090737 bytes; ảnh đầu ra thành công 128951 bytes. Mẫu demo là ảnh stock, chỉ dùng để có giả định dung lượng/throughput, không đại diện dữ liệu sinh viên.
- Không tính VAT, data transfer out, CloudWatch Logs, API Gateway, ALB, SQL Server/RDS, MinIO/EFS, NAT Gateway, retries, Step Functions, SQS, chiết khấu và AWS Free Tier. S3 request GET/PUT prices là giá tham khảo công khai, cần kiểm tra lại AWS Pricing Calculator trước khi lập dự toán chính thức.

## Kết quả ước tính

| Hạng mục | Lambda Serverless | Fargate Container |
|---|---:|---:|
| Compute + request / Fargate compute | $0.011689 | $11.245650 |
| S3 request + storage dùng chung | $0.064659 | $0.064659 |
| **Tổng / 1.000 ảnh** | **$0.076348** | **$11.310309** |

Lưu ý: Fargate total là trường hợp 1 task 0.25 vCPU/0.5 GB giữ luôn trong 730 giờ và chỉ xử lý 1.000 ảnh trong tháng. Nếu task chỉ bật theo thời gian batch, phải thay 730 giờ bằng thời gian Task thực tế. Mô hình hiện tại chưa tính phí ECR image pull, CloudWatch Logs hoặc tải dữ liệu ra Internet.

## Ước tính động trong Tab 2 theo lô ảnh được upload

Ba biểu đồ động trong Tab 2 không đọc lại số liệu pilot cố định ở trên. Chúng lấy `processing_ms`, thời gian request đo từ Streamlit, dung lượng file đầu vào/đầu ra và trạng thái của đúng lô vừa chạy.

- Biểu đồ độ trễ dùng `processing_ms` trả về từ Image Core, vẽ theo từng ảnh và các thống kê Mean/Median/P95/P99.
- Biểu đồ thông lượng dùng thời gian batch thực tế để tính ảnh/giây toàn lô; breakdown theo loại ảnh dùng tổng thời gian request tương ứng.
- Biểu đồ chi phí ngoại suy lên 1.000 ảnh từ trung bình của lô hiện tại. Lambda dùng `processing_ms` làm proxy thời gian compute, 1 GB x86 và request charge. Fargate dùng cấu hình giả định 0,25 vCPU/0,5 GB và thời gian request local làm proxy cho thời gian task hoạt động theo batch (không phải task chạy 730 giờ/tháng). S3 tính 1 PUT ảnh gốc/ảnh upload và 1 PUT ảnh chuẩn hóa cho mỗi ảnh thành công, cộng lưu trữ một tháng theo dung lượng quan sát. API hiện tại xử lý bytes trong RAM sau khi upload ảnh gốc, nên không cần GET object từ S3 trong chính lượt chuẩn hóa.

Các thời gian local chỉ là proxy; không đại diện thời gian thực thi Lambda/Fargate. Đây là mô hình minh họa động cho bộ ảnh đang chọn, không phải hóa đơn, phép đo cloud hoặc báo giá cam kết. Chưa gồm VAT, data transfer, logs, API Gateway/ALB, database, ECR, retries, chi phí khởi chạy task và Free Tier.
