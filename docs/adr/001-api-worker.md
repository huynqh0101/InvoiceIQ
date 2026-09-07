# ADR-001 — Tách API và worker trong cùng ứng dụng

**Đã chấp thuận ngày 30/12/2026** · [So sánh hai phương án](../architecture/system-design.md)

## Bối cảnh

Điều tra INV-125 có thể cần đến sáu lượt gọi công cụ. Kế toán cần xem kết quả đối soát ngay cả khi mô hình gặp lỗi hoặc trình duyệt bị đóng. Kho có thể bổ sung phiếu khi một lần điều tra còn chạy.

## Quyết định

Chọn phương án B. Dùng một codebase Python chia module, khởi động FastAPI và worker thành hai tiến trình riêng. PostgreSQL lưu cả dữ liệu nghiệp vụ và hàng đợi ban đầu.

- API tạo lần chạy và việc chờ trong cùng transaction. Sau khi commit, trả HTTP 202 và đường dẫn xem kết quả.
- Worker nhận việc có thời hạn, lưu số liệu đối soát trước khi gọi Agent và chỉ gọi khi cần điều tra. Không giữ khóa trong lúc chờ dịch vụ ngoài.
- Một lần chạy giữ nguyên giới hạn sáu lượt gọi dù đổi worker. Kết quả đến muộn không được thay thế phiên bản đang chờ duyệt.
- Backend kiểm tra quyền và phiên bản khi xét duyệt. Agent chỉ tra cứu bằng chứng và đề xuất.

## Đánh đổi

Phương án A xử lý trong một yêu cầu HTTP, dễ chạy thử hơn nhưng cần xử lý riêng khi kết nối hoặc tiến trình bị ngắt. B cần thêm cơ chế tiếp quản, chống ghi trùng và theo dõi thời gian chờ. MVP dùng chung PostgreSQL để việc tạo hồ sơ chạy và đưa vào hàng đợi có thể commit cùng nhau.

## Khi nào xem xét lại

Đo tuổi việc chờ lâu nhất, thời gian nhận việc, số lần tiếp quản và mức tranh chấp khóa. Chỉ đánh giá hàng đợi riêng khi có bằng chứng tải nền ảnh hưởng truy vấn nghiệp vụ hoặc cần điều phối ngoài phạm vi PostgreSQL.

Các bảng và chỉ mục trong [thiết kế dữ liệu](../architecture/database-design.md) là đề xuất triển khai, có thể thay đổi mà vẫn giữ quyết định này.
