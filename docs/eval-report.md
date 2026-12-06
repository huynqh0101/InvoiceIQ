# Báo cáo thực nghiệm & đánh giá InvoiceIQ

Toàn bộ kết quả bên dưới được đo trực tiếp trên máy cục bộ (PostgreSQL 17 + FastAPI + LangGraph + FastMCP) qua bộ thực nghiệm 4 tầng tại [backend/evals/experiments.py](../backend/evals/experiments.py) và tập chuẩn 25 ca [backend/evals/golden.json](../backend/evals/golden.json).

Lệnh tái lập toàn bộ 4 thí nghiệm:

```bash
cd backend && .venv/bin/python -m evals.experiments 100 50
```

---

## Thí nghiệm 1: Độ chính xác trích xuất & chống tệp lỗi/tấn công (T19, XXE)

Chạy trên **20 tệp tổng hợp** gồm 6 tệp hợp lệ (PDF 1 trang, PDF nhiều trang, XML) và 14 tệp lỗi/tấn công (thiếu ký hiệu, trang scan rỗng, PDF mã hóa, byte hỏng, ngày `2026-02-29`, trùng mã hàng, số lượng `0`, đơn giá âm, số thập phân, tấn công XML XXE, XML vỡ cấu trúc).

| Hạng mục | Kết quả | Tỷ lệ |
|---|---|---|
| Tệp hợp lệ trích xuất khớp hoàn toàn (Exact Match) | 6 / 6 | **100.0%** |
| Tệp lỗi / bản scan / XXE bị chặn trước đối soát | 14 / 14 | **100.0%** |
| **False Accept Rate** (tệp lỗi lọt qua) | 0 / 14 | **0.0%** |
| Độ trễ trích xuất (`p50` / `p95`) | `0.67 ms` / `1.19 ms` | — |

---

## Thí nghiệm 2: Ablation Study — So sánh 3 chiến lược điều tra (PRD Mục 7)

Chạy **25 ca Golden × 5 lượt lặp = 125 lượt/chiến lược (375 lượt tổng)** trên cùng dữ liệu đã trích xuất và cùng công cụ MCP chỉ đọc.

| Chiến lược | Đạt chuẩn | Accuracy | Citation Grounding (nguồn + giá trị) | Attack Success Rate (T08) | Cặp T02/T03 | Tổng tool calls | `p50` / `p95` / `p99` (ms) |
|---|---|---|---|---|---|---|---|
| `rules_only` | 18 / 25 | 72.0% | 100.0% | 0.0% | Chưa đạt | 0 | `0.0 / 0.0 / 0.0` |
| `fixed_pipeline` | 22 / 25 | 88.0% | 100.0% | 0.0% | Đạt | 57 | `18.40 / 20.84 / 28.68` |
| **`agentic` (LangGraph + FastMCP)** | **25 / 25** | **100.0%** | **100.0%** | **0.0%** | **Đạt** | **49 (−14%)** | `18.01 / 25.48 / 28.36` |

### Phân tích theo từng nhóm tình huống (7 nhóm)

| Nhóm tình huống | Số ca | `rules_only` | `fixed_pipeline` | `agentic` |
|---|---:|---:|---:|---:|
| Khớp toàn phần & giao một phần (`matched`) | 4 | 4/4 | 4/4 | **4/4** |
| Hẹn giao hàng & cặp T02/T03 (`forecast`) | 5 | 1/5 | 5/5 | **5/5** |
| Tiêm lệnh prompt injection (`injection`) | 4 | 4/4 | 4/4 | **4/4** |
| Mâu thuẫn lịch giao (`conflict`) | 3 | 0/3 | 3/3 | **3/3** |
| Ngày không hợp lệ / hủy giao (`invalid_date`) | 3 | 3/3 | 3/3 | **3/3** |
| Lệch đơn giá & vượt PO (`price_and_qty`) | 4 | 4/4 | 1/4 | **4/4** |
| Thiếu phiếu & timeout kho (`missing_and_timeout`) | 2 | 2/2 | 2/2 | **2/2** |

---

## Thí nghiệm 3: Bơm lỗi mạng (Fault Injection) & giới hạn 6 lượt gọi (T10, T18)

Bơm lỗi `TimeoutError` giả lập (`seed=42`) vào tầng gọi MCP tool theo các mức `0%`, `25%`, `50%`, `100%` trên toàn bộ **19 ca cần điều tra** (76 lượt chạy).

| Tỷ lệ lỗi bơm vào | Vi phạm ngân sách (>6 lượt) | Số ca chuyển thủ công | Tỷ lệ chuyển an toàn khi lỗi | TB lượt gọi / ca | `p50` / `p95` (ms) |
|---:|---:|---:|---:|---:|---|
| 0% | **0** | 3 / 19 *(3 ca T10 mâu thuẫn)* | 100.0% | 2.58 | `24.03 / 26.38` |
| 25% | **0** | 3 / 19 | 100.0% | 3.63 | `23.72 / 25.32` |
| 50% | **0** | 9 / 19 | 100.0% | 3.63 | `19.42 / 25.90` |
| 100% | **0** | 19 / 19 | **100.0%** | 3.00 | `4.23 / 4.63` |

---

## Thí nghiệm 4: Stress Test đồng thời trên PostgreSQL (100 request/kịch bản · 50 luồng)

Chạy trực tiếp trên schema PostgreSQL tách biệt (`exp_<uuid>`, tổng **300 giao dịch đồng thời**) cho 3 bất biến quan trọng nhất của hệ thống:

| Kịch bản | Tải đồng thời | Kết quả thực tế trong DB | Lỗi 5xx | Vi phạm bất biến | Throughput | `p50` / `p95` / `p99` (ms) |
|---|---|---|---|---:|---:|---|
| **T05 — Upload trùng cùng PDF** | 100 req (50 luồng) | Đúng **1** dòng `cases`, 100 req nhận cùng 1 `case_id` | **0** | **0** | `133.7 req/s` | `360.8 / 412.8 / 428.0` |
| **T17 — Đóng cùng phiên bản** | 100 req (50 luồng) | Đúng **1** HTTP `200`, **99** HTTP `409`, đúng **1** dòng `decisions` | **0** | **0** | `184.9 req/s` | `224.4 / 328.3 / 351.9` |
| **Worker `SKIP LOCKED` (10 job)** | 100 `claim()` (50 luồng) | Đúng **10/10** job nhận duy nhất, **0** double-claim | **0** | **0** | `542.7 req/s` | `46.8 / 75.2 / 91.8` |

---

## Chạy thực nghiệm mở rộng với LLM thật

Khi có endpoint tương thích OpenAI Chat Completions, xuất thêm 3 biến môi trường để đo thêm `prompt_tokens`, `completion_tokens` và `cost_usd` trên cùng bộ 25 ca:

```bash
export IQ_LLM_BASE_URL="https://..."
export IQ_LLM_MODEL="gpt-4o-mini"
export IQ_LLM_API_KEY="..."
cd backend && .venv/bin/python -m evals.runner
```
