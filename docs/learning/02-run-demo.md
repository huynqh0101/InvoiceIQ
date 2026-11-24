# Bài 2 — Chạy hai lần đối soát INV-125

Đây là bài demo dòng lệnh ban đầu. Để dùng giao diện có đăng nhập và tải PDF, xem [bài 3](03-web-workflow.md).

Bạn sẽ thấy cùng một hóa đơn chuyển từ chênh lệch 100 triệu đồng sang khớp số liệu sau khi kho bổ sung GR-03. Bản demo chỉ dùng dữ liệu mô phỏng, một mặt hàng và một hàm giả lập Agent. Chưa có đăng nhập, tải PDF, duyệt hồ sơ hay gọi mô hình AI. Chỉ chạy trên máy cá nhân.

## Chạy thử

Cần Docker Compose, uv và Python 3.12 trở lên. Mở ba terminal tại thư mục InvoiceIQ.

**Terminal 1** chạy database và API trên máy cục bộ.

```bash
docker compose up -d --wait db
cd backend
uv sync --locked
uv run alembic upgrade head
uv run uvicorn app.main:app --port 8125
```

**Terminal 2** chạy worker.

```bash
cd backend
uv run python -m app.worker
```

**Terminal 3** gửi dữ liệu và đọc kết quả.

```bash
cd backend
uv run demo.py
```

Mỗi lần chạy script tạo một hồ sơ mẫu riêng. Mở đường dẫn History mà script in ra để xem hai kết quả. Bạn cũng có thể mở [Swagger UI](http://127.0.0.1:8125/docs).

| Lần | Kho ghi nhận | Chênh lệch | Trạng thái |
|---|---:|---:|---|
| 1 | 950 | 100.000.000 đồng | review |
| 2 | 1.000 | 0 đồng | matched |

Hai lần dùng cùng dữ liệu hóa đơn. Ký hiệu v1 và v2 trên màn hình là phiên bản dữ liệu hồ sơ. Trạng thái matched chỉ nói rằng số liệu đã khớp.

## Lần theo code

1. [API](../../backend/app/main.py) tạo hồ sơ demo với hai phiếu kho. Khi yêu cầu đối soát, API chốt dữ liệu, lưu lần chạy và tạo việc trong cùng transaction. HTTP 202 cho biết việc đã được tiếp nhận.
2. [Worker](../../backend/app/worker.py) nhận việc trong 30 giây. Nếu worker dừng giữa chừng, worker khác có thể nhận lại việc sau khi hết hạn. Mã giữ việc cũ mất hiệu lực.
3. [Hàm đối soát](../../backend/app/matching.py) tính 1.000 − 950 = 50 chiếc. Backend lưu số liệu trước khi hàm giả lập Agent đưa ra gợi ý dựa trên email.
4. [Script demo](../../backend/demo.py) thêm GR-03 rồi yêu cầu đối soát lần hai. Dữ liệu đã khớp nên worker bỏ qua hàm giả lập. Báo cáo lần đầu vẫn giữ 950 chiếc.

[Migration](../../backend/migrations/versions/001_demo.py) dùng bốn bảng demo_cases, receipt_events, runs và jobs. Các bản chụp và kết quả tạm lưu bằng JSONB để thử luồng xử lý trước khi tách các bảng chi tiết trong [ERD](../architecture/database-design.md). Mỗi phiên bản chỉ có một lần chạy. Bản demo chưa có cơ chế chạy lại thủ công trên cùng phiên bản.

## Kiểm thử và dừng demo

Từ backend, chạy lệnh sau trên Linux hoặc macOS. Hai test tích hợp tạo schema riêng rồi xóa schema đó sau khi chạy. Chỉ dùng database local dành cho demo.

```bash
IQ_TEST_DB=1 uv run pytest -q
```

Nhấn Ctrl+C ở hai terminal chạy API và worker. Từ thư mục InvoiceIQ, chạy `docker compose stop db` để dừng PostgreSQL và giữ dữ liệu.
