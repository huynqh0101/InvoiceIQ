# PostgreSQL và ERD cho InvoiceIQ

**Bản thiết kế logic 0.1** · [ADR-001](../adr/001-api-worker.md) · [PRD v0.2](../PRD.md) · [Quy trình nghiệp vụ](../business-analysis.md)

Nếu bạn mới bắt đầu, hãy đọc [bài 1 — Một hóa đơn, hai lần kiểm tra](../learning/01-invoice-lifecycle.md) trước. Tài liệu này dùng để tra cứu khi thiết kế database.

## 1. Đọc mô hình qua INV-125

Một hồ sơ giữ nhiều lần đối soát. Mỗi lần chạy tham chiếu đúng phiên bản hóa đơn và bản chụp nguồn tại thời điểm kiểm tra. Kho gửi thêm phiếu tạo lý do để tính lại. Worker khởi động lại chỉ tiếp tục lần chạy đang có.

| Dữ liệu | Lần 1 | Lần 2 |
|---|---|---|
| Phiên bản hóa đơn | INV-125 v1 | INV-125 v1 |
| Phiếu đã xác nhận | GR-01, GR-02 | GR-01, GR-02, GR-03 |
| Số lượng hóa đơn / thực nhận | 1.000 / 950 | 1.000 / 1.000 |
| Chênh lệch trước thuế | 100.000.000 đồng | 0 đồng |
| Căn cứ | EMAIL-17 chỉ nêu lịch giao | GR-03 xác nhận thêm 50 chiếc |
| Điều tra | Agent tra cứu bổ sung | Bỏ qua Agent |

Bản 1 vẫn truy cập được khi kế toán đang xem bản 2. Không dựng lại báo cáo cũ từ trạng thái kho hiện tại.

## 2. Sơ đồ quan hệ

~~~mermaid
erDiagram
    cases ||--|{ invoice_revisions : has
    invoice_revisions ||--o{ invoice_lines : contains
    invoice_revisions ||--o{ runs : checked_in
    runs ||--|| jobs : schedules
    runs ||--o{ match_lines : produces
    invoice_lines ||--o{ match_lines : compared_in
    runs ||--o{ evidence : captures
    match_lines ||--o{ citations : supports
    evidence ||--o{ citations : referenced_by
    runs ||--o{ tool_calls : budgets
    runs ||--o{ decisions : reviewed_in
    cases ||--o{ audit_events : records
    users ||--o{ decisions : makes
~~~

Sơ đồ tập trung vào hồ sơ và nguồn chứng minh. Bảng phụ chống trùng yêu cầu, đăng ký khóa nghiệp vụ và nhận sự kiện được mô tả riêng bên dưới.

## 3. Bảng và ràng buộc đề xuất

MVP phục vụ một doanh nghiệp. Dùng UUID cho ID, timestamptz cho thời điểm, date cho ngày hóa đơn, bigint cho số lượng nguyên và số tiền VND. Ép sang numeric khi nhân để kiểm tra phạm vi trước khi lưu. Số hóa đơn và mã hàng là text để giữ số 0 đầu chuỗi.

| Bảng | Dữ liệu và ràng buộc |
|---|---|
| users | ID người dùng, vai trò kế toán hoặc người duyệt, trạng thái hoạt động. |
| cases | ID hồ sơ, file_hash UNIQUE, đường dẫn PDF, trạng thái nghiệp vụ, version tăng khi có thay đổi ảnh hưởng xét duyệt, current_run_id có thể trống, duplicate_of trỏ hồ sơ gốc. |
| invoice_revisions | case_id, revision, nhà cung cấp, ký hiệu, số hóa đơn, ngày, mã PO, người sửa và lý do. UNIQUE(case_id, revision). Giữ cả bản trích xuất thiếu trường, kiểm tra đủ trước khi xác nhận. |
| invoice_lines | revision_id, line_no, mã hàng, số lượng, đơn giá, trang PDF. UNIQUE(revision_id, line_no). Khi xác nhận, kiểm tra mã hàng không lặp và giá trị hợp lệ. |
| runs | case_id, revision_id, case_version, cutoff_at, rule_version, trạng thái xử lý, kết quả điều tra, previous_run_id. Khóa ngoại ghép bảo đảm phiên bản và lần chạy trước thuộc cùng hồ sơ. |
| jobs | run_id vừa là khóa chính vừa là khóa ngoại, status, available_at, lease_until, lease_token, attempts. Một việc cho mỗi lần chạy, tiếp quản trên cùng dòng. |
| evidence | run_id, loại nguồn, mã chứng từ, mã dòng hoặc vị trí, phiên bản và nội dung đã chốt. UNIQUE(run_id, source_type, source_id, locator, source_version). Các cột khóa bắt buộc có giá trị. |
| match_lines | run_id, invoice_line_id, lượng đặt, lượng nhận, đơn giá đặt, chênh lệch và lý do. UNIQUE(run_id, invoice_line_id). Thiếu dữ liệu thì lượng nhận và chênh lệch để trống. |
| citations | run_id, match_line_id, evidence_id, claim_key. Khóa ngoại ghép theo run_id để ngăn trích nguồn từ lần chạy khác. |
| tool_calls | run_id, slot, tên công cụ, trạng thái, thời gian và lỗi. UNIQUE(run_id, slot) và CHECK(slot BETWEEN 1 AND 6), cả hai cột NOT NULL. |
| decisions | run_id, submitted_version, reviewer_id, hành động, lý do, thời điểm. UNIQUE(run_id, submitted_version). Khi trả lại bắt buộc có lý do. Lần trình lại tăng version. |
| audit_events | case_id, request_id, tác nhân, thời điểm, phiên bản, hành động và kết quả. Chỉ ghi thêm, kể cả khi yêu cầu bị từ chối. |

Với mọi khóa ngoại ghép, tạo khóa UNIQUE tương ứng trên bảng cha. Dùng khóa ghép cho current_run_id để ngăn liên kết sang hồ sơ khác. Trạng thái chạy của worker tách khỏi trạng thái xét duyệt. Hoàn thành việc nền không đóng hồ sơ.

## 4. Giao dịch cần kiểm thử

### Tiếp nhận và kiểm tra trùng — T05, T12, T13, T19

- Dựa vào file_hash để hai yêu cầu cùng tệp nhận cùng ID. Đăng ký khóa nghiệp vụ trong invoice_keys với bộ khóa UNIQUE gồm nhà cung cấp, ký hiệu và số hóa đơn. Hồ sơ nghi trùng vẫn lưu được vì chỉ hồ sơ gốc giữ khóa.
- Đăng ký PO trong po_claims theo nhà cung cấp và mã PO. Nếu hồ sơ khác đã giữ PO, chuyển kiểm tra thủ công. Xử lý khóa hóa đơn trước khóa PO. Khi sửa định danh, kiểm tra lại và cập nhật cả hai đăng ký trong một transaction.
- Lưu khóa yêu cầu trong requests theo người dùng, thao tác và Idempotency-Key. So dấu nhận diện nội dung trước khi trả lại kết quả đã lưu. Kiểm tra quyền trên mọi lần gửi lại.

### Tiếp nhận phiếu kho — T01, T04, T06, T07, T11, T14, T15

- Ghi nhận sự kiện trong receipt_events với khóa UNIQUE theo nguồn, mã GR, mã dòng và phiên bản. Nếu trùng, dừng trước khi tăng version. Chỉ phiên bản mới hơn có hiệu lực mới làm thay đổi dữ liệu.
- Khóa dòng cases, rút yêu cầu duyệt cũ khi dữ liệu thay đổi, tạo runs và jobs trong cùng transaction khi cần đối soát lại. Với hồ sơ đã đóng, ghi nhận sự kiện để xử lý thủ công theo giới hạn MVP.
- Chỉ cộng phiên bản hợp lệ mới nhất của từng dòng tại cutoff_at. Với API mô phỏng, chốt cả thời điểm hệ thống biết sự kiện để phiếu đến muộn không lọt vào báo cáo cũ. Phân biệt nguồn lỗi, không có phiếu và có phiếu nhưng chưa đủ hàng.

### Nhận việc và giới hạn Agent — T02, T03, T08, T10, T18

1. Trong transaction ngắn, chọn việc đến hạn hoặc quá hạn giữ bằng FOR UPDATE SKIP LOCKED. Sắp theo thời điểm đến hạn và run_id. Cấp token mới, tăng attempts, cập nhật lease_until theo đồng hồ database rồi commit.
2. Kiểm tra token và hạn giữ khi ghi dữ liệu. Lưu kết quả từng dòng trước khi gọi mô hình. Nếu đã lưu xong ở lần nhận trước, dùng lại bản chụp đó.
3. Khóa dòng jobs khi cấp slot. Mỗi lượt gọi hoặc retry chiếm một slot trước khi gửi. Lượt dang dở vẫn tính vào ngân sách. Không giữ transaction khi gọi mạng.
4. Khi hoàn tất, kiểm tra lại token và phiên bản hồ sơ. Token hết hiệu lực thì từ chối ghi. Nếu phiên bản cũ, chỉ hoàn thiện lịch sử lần chạy đó. Giữ thứ tự khóa cases rồi jobs nếu cùng cần cả hai.

### Xét duyệt — T09, T16, T17, T20

Khóa hồ sơ, kiểm tra quyền, phiên bản đã trình, current_run_id và điều kiện đóng. Lưu quyết định, thay đổi trạng thái, tăng version và ghi nhật ký trong cùng transaction. Yêu cầu khác khóa nhưng cùng phiên bản cũ nhận 409. Ghi yêu cầu bị từ chối riêng sau rollback.

## 5. Chỉ mục và kế hoạch kiểm chứng

- jobs(available_at, run_id) cho trạng thái chờ và jobs(lease_until, run_id) cho trạng thái đang chạy, dùng hai chỉ mục có điều kiện.
- runs(case_id, cutoff_at DESC) cho lịch sử, audit_events(case_id, created_at DESC) cho tra cứu quyết định.
- Đo trên dữ liệu mô phỏng bằng EXPLAIN ANALYZE trước khi bổ sung chỉ mục. Tránh tạo lại chỉ mục đã có từ khóa chính và UNIQUE.
- Dùng PostgreSQL với hai kết nối độc lập để thử tải trùng, nhận cùng việc, tiếp quản sau hết hạn, tranh slot cuối và duyệt đồng thời. Kết quả mong đợi là một hồ sơ gốc, một token có hiệu lực, tối đa sáu lượt và một quyết định cho mỗi phiên bản trình.

[Migration 001](../../backend/migrations/versions/001_demo.py) mới triển khai bốn bảng cho demo. Mô hình đầy đủ trong tài liệu này vẫn là đề xuất.

[Tra cứu 16 bảng qua ví dụ INV-125](../learning/01-invoice-reference.md)
