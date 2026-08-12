# So sánh với phạm vi InvoiceIQ

Bảng ghi nhận những phần đã đọc trong [mã nguồn và test](github-repository-analysis.md). Phần chưa khảo sát không được xem là tính năng còn thiếu của dự án khác.

| Repo | Điểm đáng học | Ca kiểm chứng cho InvoiceIQ |
|---|---|---|
| Docket Agent | Đánh giá bằng chứng và kiểm soát phê duyệt | Xóa email dự kiến giao hàng. Báo cáo phải bỏ ngày dự kiến nhưng vẫn giữ số lượng chênh lệch. |
| Autonomous P2P | Phân nhánh sau khi đối chiếu | Hồ sơ đủ chứng từ và khớp hoàn toàn phải dùng 0 lượt gọi LLM. |
| Procurement Triage | Quan sát từng lần gọi và xử lý lỗi | API kho hết thời gian chờ phải trả về trạng thái chưa đủ dữ liệu. |
| Invoice Reconciliation Engine | Kiểm tra số lượng và ngày trên nhiều GR | Chạy lại sau khi nhập thêm hàng phải giữ các dòng GR cũ và chỉ tính phiếu mới một lần. |

## Phần đáng đầu tư

Docket Agent đã có đánh giá trích dẫn và kiểm tra phê duyệt. Để thể hiện năng lực backend lẫn AI, bản demo nên giải thích **vì sao cùng một hóa đơn có hai kết luận khác nhau ở hai thời điểm**.

- Lần 1 có 950 chiếc được kho xác nhận. Email hẹn giao thêm 50 chiếc chỉ hỗ trợ đề xuất hỏi lại kho.
- Lần 2 có thêm GR-03 xác nhận 50 chiếc. Backend tính lại, hiển thị mức chênh lệch từ 50 xuống 0 và chỉ ra dòng nguồn mới.
- Phát lại sự kiện GR-03. Tổng lượng giữ nguyên 1.000 chiếc, lịch sử lần 1 vẫn truy cập được.

Đây là trọng tâm demo đề xuất. Chưa có bằng chứng cho thấy tính năng này độc quyền trên thị trường.
