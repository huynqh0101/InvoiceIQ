# InvoiceIQ

Ứng dụng đối soát hóa đơn đầu vào với đơn mua hàng (PO) và phiếu nhập kho (GR) có dẫn nguồn bằng chứng. Hệ thống dùng **PostgreSQL**, **FastAPI**, **Worker** (`FOR UPDATE SKIP LOCKED`), **LangGraph + FastMCP** (chỉ đọc), **Hybrid Policy Search** (`tsvector` + vector) và giao diện **Next.js**.

Mặc định toàn bộ luồng đối soát, tra cứu bằng chứng và đánh giá chạy hoàn toàn cục bộ không cần khóa API bên ngoài.

## Chạy ứng dụng trên máy

Cần Docker Compose, `uv`, Python 3.12+ và Node.js 20+.

1. **Khởi động PostgreSQL, Backend API và Worker** (từ thư mục gốc):
   ```bash
   python3 scripts/dev.py
   ```
   Backend chạy tại `http://127.0.0.1:8125`.

2. **Khởi động giao diện Next.js** (ở terminal thứ hai):
   ```bash
   cd frontend && npm install && npm run dev
   ```
   Mở `http://127.0.0.1:3000`, chọn vai trò **Kế toán** (`accountant` / `demo-accountant`), bấm **Mẫu INV-125 (PDF)** hoặc **Mẫu XML** để trải nghiệm luồng đối soát, bổ sung GR-03, xem lịch sử đối soát và chuyển sang **Người duyệt** (`reviewer` / `demo-reviewer`).

Chỉ dùng dữ liệu tổng hợp trên máy cá nhân.

## Kiểm thử và Đánh giá (Eval)

```bash
# Chạy toàn bộ test (unit + PostgreSQL + Playwright E2E)
cd backend && IQ_TEST_DB=1 IQ_BROWSER=1 .venv/bin/pytest -q

# Chạy bộ Golden Eval 25 ca (so sánh rules_only vs fixed_pipeline vs agentic)
cd backend && .venv/bin/python -m evals.runner --markdown

# Kiểm tra TypeScript & build Next.js
cd frontend && npm run typecheck && npm run build
```

Xem chi tiết kết quả đánh giá tại [Báo cáo đánh giá 25 ca](docs/eval-report.md).

## Tài liệu chính

- [PRD & Tiêu chí nghiệm thu T01–T20](docs/PRD.md)
- [Phân tích nghiệp vụ](docs/business-analysis.md)
- [Thiết kế hệ thống](docs/architecture/system-design.md) · [ADR 001 — API & Worker](docs/adr/001-api-worker.md) · [Thiết kế PostgreSQL](docs/architecture/database-design.md)
- [Hướng dẫn sử dụng, cấu hình LLM & chạy test](docs/learning/03-web-workflow.md) · [Bài tập cơ bản](docs/learning/01-invoice-lifecycle.md)

## Thiết lập skill Codex sau khi clone

Mở trực tiếp thư mục `InvoiceIQ` trong IDE. Các tệp skill có sẵn trong Git; kiểm tra hoặc khôi phục bằng:

```bash
python3 scripts/setup.py --check
```
