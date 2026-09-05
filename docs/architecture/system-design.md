# InvoiceIQ — Thiết kế hệ thống MVP

**Đã chọn [phương án B](../adr/001-api-worker.md)** — một ứng dụng chia module với API và worker chạy riêng. Một chương trình Python có thể cung cấp cả hai lệnh khởi động và dùng chung PostgreSQL.

## 1. Điểm xuất phát

[README](../../README.md) có hướng dẫn chạy thử. Khi chọn kiến trúc, dự án chưa có API, schema hay dữ liệu cần di chuyển. [PRD v0.2](../PRD.md) giới hạn MVP ở một doanh nghiệp mô phỏng, PDF có lớp văn bản và một hóa đơn cho mỗi PO. [Phân tích nghiệp vụ](../business-analysis.md) quy định ai được trình và đóng hồ sơ. Chưa có số đo tải hoặc yêu cầu độ trễ.

Với INV-125, kho xác nhận 950 chiếc trên 1.000 chiếc ghi trên hóa đơn. Backend phải trả được chênh lệch 50 chiếc ngay cả khi dịch vụ mô hình gặp lỗi. Khi GR-03 xác nhận 50 chiếc còn lại, báo cáo mới phải giải thích được thay đổi mà không cần gọi lại mô hình.

## 2. Hai phương án

| Tiêu chí | A · Xử lý trong yêu cầu HTTP | B · API và worker dùng chung mã nguồn |
|---|---|---|
| Quyền sở hữu | API điều phối từ đầu đến cuối. Các module bên dưới sở hữu dữ liệu nghiệp vụ. | API tạo lần chạy. Worker nhận việc, điều phối công cụ và lưu kết quả qua cùng các module. |
| Giao tiếp | POST tạo lần chạy, gọi trực tiếp investigate(run_id), trả 201 sau khi xong. | POST lưu lần chạy và việc cần xử lý trong cùng transaction, trả 202. Giao diện đọc kết quả qua GET. |
| Khi mất kết nối | Client phải truy vấn lại bằng khóa yêu cầu. Nếu tiến trình dừng, cần phát hiện và xử lý lần chạy dang dở. | Sau khi đã lưu việc, đóng trình duyệt không làm mất yêu cầu. Worker khác có thể tiếp quản sau khi hết hạn giữ việc. |
| Độ phức tạp | Ít thành phần, dễ theo dõi từng bước. Yêu cầu có thể chờ lâu khi gọi nhiều công cụ. | Cần quản lý việc trùng, quá hạn và kết quả đến muộn. |
| Kiểm thử local | Một API, PostgreSQL và mô hình giả. Dễ đặt breakpoint. | Thêm worker. Có thể chạy từng việc trong test và mô phỏng worker dừng giữa chừng. |
| Vận hành | Theo dõi HTTP timeout và các lần chạy treo. | Theo dõi cả tuổi việc chờ lâu nhất, số lần tiếp quản và lỗi worker. Chưa cần Redis. |
| Lộ trình | Phù hợp demo ngắn. Giữ ID lần chạy và GET ngay từ đầu để chuyển sang B sau này. | Khởi tạo bảng việc cùng schema đầu tiên. Khi chuyển từ A, cập nhật client hỗ trợ 202 trước, chỉ đưa lần chạy mới vào hàng đợi. |

**Lý do chọn B** — T18 cho phép một lần điều tra kéo dài qua sáu lượt gọi. B tách thời gian chờ này khỏi phiên HTTP và cho phép thử nghiệm phục hồi sau lỗi. Nếu ưu tiên có demo đồng bộ sớm nhất, A tiết kiệm phần quản lý worker. Cả hai dùng một bộ quy tắc nghiệp vụ.

## 3. Từ quy trình thủ công đến phương án B

~~~mermaid
flowchart LR
    subgraph OLD[Quy trình mô phỏng hiện tại]
        K[Kế toán] --> S[Tra PO, GR và email]
        S --> H[Tổng hợp để trình duyệt]
    end
    subgraph NEW[InvoiceIQ]
        U[Giao diện] --> API[FastAPI]
        API --> DB[(PostgreSQL)]
        API --> F[PDF gốc]
        W[Worker] <--> DB
        W --> R[Đối soát]
        R -->|Cần điều tra| A[Agent chỉ đọc]
        A --> E[Nguồn bằng chứng mô phỏng]
    end
~~~

Đề xuất dùng Python, FastAPI, PostgreSQL và Alembic. Ban đầu lưu PDF ngoài thư mục web trên ổ đĩa cục bộ. API trích xuất mẫu nhỏ và lưu dữ liệu để kế toán xác nhận. Worker đọc dữ liệu đã xác nhận, lấy PO và GR qua cùng lớp truy cập nguồn mô phỏng mà Agent sử dụng. Chỉ backend được ghi kết quả. Chưa cần cơ sở dữ liệu vector, dịch vụ MCP riêng hay nhiều Agent để chạy kịch bản đầu.

## 4. Ranh giới module

| Module | Dữ liệu được quyền ghi | Giao diện nghiệp vụ |
|---|---|---|
| intake | PDF, thông tin nhận dạng và các bản sửa có lý do | accept(file, actor), confirm(invoice_id, revision, fields, reason) |
| cases | Hồ sơ, phiên bản hiện tại và trạng thái xét duyệt | start_run(case_id, expected_version), submit(case_id, version), decide(case_id, version, action, reason) |
| sources | Bản chụp nguồn, ID và phiên bản từng dòng chứng từ | snapshot(po_id, cutoff), read_evidence(snapshot_id, ref) |
| matching | Kết quả từng dòng do backend tính bằng số nguyên VND | compare(invoice_revision, snapshot) trả trạng thái, chênh lệch và nguồn |
| investigation | Lượt gọi, bằng chứng, đề xuất và thông tin còn thiếu | investigate(run_id), verify_claims(run_id, claims) |
| jobs | Việc chờ, thời hạn giữ việc, số lần nhận việc | claim(), complete(job_id, lease_token) |
| audit | Nhật ký chỉ ghi thêm | record(actor, action, version, outcome, request_id) |

Giao diện xếp bằng chứng theo dòng hàng để người duyệt có thể mở đúng trang PDF, dòng GR hoặc thư. Agent chỉ nhận các công cụ đọc theo phạm vi hồ sơ. Mã điều phối ghi báo cáo qua module investigation, không cấp kết nối database cho mô hình.

## 5. Giao tiếp với client theo phương án B

| API dự kiến | Đầu vào và kết quả |
|---|---|
| POST /invoices | PDF và Idempotency-Key. Tạo hồ sơ hoặc trả ID hồ sơ cũ nếu tệp giống hệt. |
| POST /cases/{id}/confirm | Trường đã xác nhận, số phiên bản, lý do nếu sửa. Lưu lịch sử giá trị cũ và mới. |
| POST /cases/{id}/runs | Phiên bản dự kiến và Idempotency-Key. Trả 202 cùng run_id và đường dẫn theo dõi. |
| GET /runs/{id} | Trả tiến độ, kết quả từng dòng, nguồn, trạng thái điều tra và ID bản trước để so sánh. |
| POST /cases/{id}/submit | Kế toán gửi run_id và phiên bản. Chỉ nhận bản hiện hành đủ điều kiện. |
| POST /cases/{id}/decisions | Người duyệt gửi run_id, phiên bản, close hoặc return, lý do và Idempotency-Key. |

Backend lấy danh tính từ phiên xác thực. Trả 403 khi sai quyền, 409 khi phiên bản cũ hoặc cùng khóa nhưng khác nội dung, 422 khi thiếu lý do trả lại. Kiểm tra quyền trước khi trả kết quả đã lưu. Cùng khóa và cùng nội dung trả lại kết quả ban đầu cho đúng người gọi.

## 6. Tính nhất quán và phục hồi

1. **Tiếp nhận.** Ràng buộc UNIQUE theo doanh nghiệp và dấu nhận diện nội dung tệp chống tạo trùng đồng thời. Tệp khác trùng bộ mã nhà cung cấp, ký hiệu và số hóa đơn được liên kết với hồ sơ gốc để kiểm tra. Khác số nhưng cùng PO chuyển thủ công.
2. **Đối soát.** Chốt phiên bản hóa đơn, quy tắc và dữ liệu nguồn cho mỗi lần chạy. Chỉ tính một lần cho mỗi dòng GR đã xác nhận, chọn đúng phiên bản tại thời điểm chốt. Cùng sự kiện gửi lại không tạo việc mới. Nếu kho trả danh sách rỗng hoặc lỗi kết nối, trả hai lý do riêng và không gán lượng nhận bằng 0.
3. **Điều tra.** Lưu kết quả đối soát trước khi gọi mô hình. Khi khớp, bỏ qua Agent. Với sai lệch, kiểm tra mã nguồn trích dẫn và giá trị theo bản chụp. Từ chối khẳng định không có căn cứ. Dữ liệu từ email không thể đổi quyền hoặc trạng thái.
4. **Giới hạn và thử lại.** Cấp số lượt từ 1 đến 6 trong transaction ngắn trước mỗi lần gọi công cụ, kể cả retry. Không giữ khóa database trong lúc chờ mạng. Nếu worker chết sau khi nhận lượt, vẫn tính lượt đó. Khi hết lượt mà chưa đủ căn cứ, chuyển kiểm tra thủ công.
5. **Tiếp quản.** Worker nhận việc có thời hạn. Khi hết hạn, cấp mã giữ việc mới và giữ nguyên ngân sách lượt gọi. Chỉ worker đang giữ mã hợp lệ mới được ghi kết quả cuối. Nếu dịch vụ mô hình lỗi, giữ số liệu đối soát để kế toán xử lý thủ công.
6. **Chống duyệt nhầm.** Khi nguồn mới làm đổi dữ liệu, tăng phiên bản hồ sơ và rút yêu cầu duyệt cũ trong cùng transaction. Kết quả cũ đến muộn chỉ thuộc lịch sử. Đóng hồ sơ cần đúng phiên bản và trạng thái chờ duyệt. Ghi quyết định và nhật ký thành công cùng transaction. Ghi cả yêu cầu bị từ chối vào nhật ký độc lập.

## 7. Kiểm chứng thiết kế

| Ca trong PRD | Cấp kiểm thử và điều kiện quan sát |
|---|---|
| T01, T06, T11 | Unit test phép tính theo dòng. Hai dòng bù trừ vẫn bị phát hiện. Khớp phần đã nhận không gọi LLM. |
| T02, T03, T08 | Dùng nguồn giả có và không có EMAIL-17. Kiểm tra trích dẫn, ngày dự kiến và quyền chỉ đọc. |
| T04, T15 | Chạy lại với GR-03 rồi phát lại cùng sự kiện. Tổng là 1.000, bản cũ vẫn là 950. |
| T05, T12, T13, T19 | Kiểm thử API và PostgreSQL với hai lần tải đồng thời, tệp nghi trùng, PO dùng lại và PDF ngoài mẫu. |
| T07, T14 | Mô phỏng timeout và danh sách rỗng, kiểm tra hai mã lý do riêng. |
| T09, T16, T17, T20 | Dùng hai phiên người dùng và hai kết nối database. Kiểm tra quyền, phiên bản, số quyết định có hiệu lực và lý do trả lại. |
| T10, T18 | Mô phỏng lỗi tạm thời và bằng chứng mâu thuẫn. Đếm số lần gửi yêu cầu thật, kể cả sau khi worker tiếp quản. |

**Thứ tự triển khai dự kiến** — Bắt đầu với T01, T02, T04 và T11 bằng dữ liệu cố định và Agent giả. Sau đó kiểm tra các ca đồng thời, dữ liệu thiếu và quyền duyệt. Cuối cùng thay Agent giả bằng mô hình thật để đo chi phí, độ trễ và độ đúng của bằng chứng theo [kế hoạch đánh giá](../research/dataset-research.md).
