# Bài 3 — Điều tra hóa đơn trên giao diện web

## Mở ứng dụng

Cần Docker Compose, Python 3.12 trở lên và uv. Từ thư mục InvoiceIQ, chạy một lệnh.

```bash
python3 scripts/dev.py
```

Trên Windows dùng `py -3 scripts/dev.py`. Script khởi động PostgreSQL 17, đồng bộ thư viện từ uv.lock, áp dụng migration và chạy API cùng worker. Nếu đã đặt DATABASE_URL, script dùng database đó và bỏ qua Docker. Chỉ dùng database riêng cho InvoiceIQ vì migration thay đổi schema.

Mở [InvoiceIQ](http://127.0.0.1:8125). Hai nút vai trò điền sẵn tài khoản mẫu.

| Vai trò | Tài khoản | Mật khẩu mặc định |
|---|---|---|
| Kế toán | accountant | demo-accountant |
| Người duyệt | reviewer | demo-reviewer |

Đây là môi trường học tập trên máy cá nhân. Chỉ dùng tài liệu giả lập. Không mở cổng dịch vụ ra Internet. Mật khẩu mẫu hiển thị trong mã giao diện. Có thể đặt IQ_ACCOUNTANT_PASSWORD và IQ_REVIEWER_PASSWORD trước khi khởi động rồi nhập mật khẩu mới trên màn hình đăng nhập.

## Thực hành với INV-125

1. Chọn **Kế toán**, đăng nhập và bấm **Dùng hóa đơn mẫu**. Ứng dụng tạo PDF có lớp văn bản rồi tải lên qua cùng API với tệp từ máy.
2. So thông tin với PDF, bấm **Xác nhận dữ liệu** rồi **Chạy đối soát**. Nếu sửa một trường, hãy nhập lý do để lưu lịch sử.
3. Kho ghi nhận 600 + 350 chiếc. Hóa đơn tính tiền 1.000 chiếc. Chênh lệch là 50 × 2.000.000 = 100 triệu đồng. EMAIL-17 ghi ngày dự kiến giao, chưa đủ để trình duyệt.
4. Bấm **Bổ sung GR-03** và xác nhận. Worker tính lại khi kho xác nhận thêm 50 chiếc. Mở danh sách lần đối soát, chuyển về lần đầu để kiểm tra báo cáo cũ vẫn giữ nguyên số liệu. Quay lại lần mới nhất.
5. Bấm **Trình duyệt**. Đăng xuất và đăng nhập bằng vai trò **Người duyệt**. Có thể trả lại kèm lý do hoặc đóng hồ sơ. Đóng hồ sơ không phát lệnh thanh toán.

Tải lại đúng PDF sẽ mở hồ sơ đã lưu, kể cả khi đã đóng. Để thử lại từ đầu mà không ảnh hưởng dữ liệu, chạy test trình duyệt bên dưới. Mỗi test dùng schema tạm riêng.

## Giới hạn của bản hiện tại

- Bộ đọc nhận PDF theo [mẫu của dự án](http://127.0.0.1:8125/api/sample.pdf), tối đa 5 MiB và 20 trang. PDF scan cần kiểm tra thủ công, chưa hỗ trợ OCR hoặc XML.
- PO, GR, email và chính sách là [dữ liệu mô phỏng](../../backend/app/sources.py). MVP chỉ đối soát tự động một hóa đơn trên mỗi PO. Hai mã hàng lệch tiền bù trừ vẫn được kiểm tra riêng.
- [Worker](../../backend/app/worker.py) lưu kết quả trước khi điều tra. [Agent](../../backend/app/investigation.py) chọn công cụ đọc chứng từ, email và chính sách với ngân sách tối đa sáu lượt, tính cả thử lại. Mặc định bộ quy tắc cục bộ chọn công cụ. Chế độ này không gọi LLM.
- Để thử mô hình hỗ trợ tool calling, đặt IQ_LLM_BASE_URL (đường dẫn gốc gồm /v1), IQ_LLM_MODEL và nếu cần IQ_LLM_API_KEY trong môi trường của worker. Mô hình nhận thông tin loại sai lệch và kết quả tra cứu dạng tổng hợp để chọn công cụ. Backend dựng kết luận và dẫn nguồn. Nếu gọi mô hình lỗi, worker chuyển sang chọn công cụ cục bộ. Không đưa khóa vào Git.
- Bản web dùng API có tiền tố /api. Các đường dẫn mô phỏng công khai của [bài 2](02-run-demo.md) vẫn hoạt động với dữ liệu riêng.

## Tự kiểm tra

Sau khi PostgreSQL đã chạy, từ thư mục backend trên Linux hoặc macOS, chạy các lệnh sau. Test trình duyệt dùng Chromium riêng, chạy một API và worker tạm thời. Các test không cần khóa LLM.

```bash
uv run --locked --group browser playwright install chromium
IQ_TEST_DB=1 IQ_BROWSER=1 uv run --locked --group browser pytest -q
uv run ruff check .
```

Dừng API và worker bằng Ctrl+C tại terminal chạy dev.py. Chạy `docker compose stop db` từ thư mục gốc nếu muốn dừng PostgreSQL mà vẫn giữ dữ liệu.
