---
name: invoiceiq-domain
description: Apply to InvoiceIQ invoice ingestion, PO and receipt matching, investigation evidence, review states, and related acceptance tests. Skip unrelated tooling and UI styling.
---

# Nghiệp vụ InvoiceIQ

Đọc phần liên quan trong [PRD](../../../docs/PRD.md) và [phân tích nghiệp vụ](../../../docs/business-analysis.md). Dùng mã T và UC để liên kết hành vi với tiêu chí nghiệm thu. Đề xuất trong docs/research chỉ là tài liệu tham khảo.

- Xác định dòng hóa đơn, dòng PO, các dòng GR đã xác nhận và thời điểm chốt dữ liệu. Tách số đã đặt, số đã nhận và số lập hóa đơn.
- Đối chiếu từng dòng bằng backend. Phân biệt một phần đơn hàng đã giao, thiếu phiếu, nguồn không phản hồi và hóa đơn khác số cùng PO.
- Agent chỉ đọc bằng chứng. Thư hẹn giao hàng không xác nhận hàng đã nhập. Đối chiếu từng kết luận với nguồn trong đúng lần chạy.
- Kiểm tra quyền và phiên bản khi duyệt. Giữ lịch sử cũ khi dữ liệu thay đổi. Đóng hồ sơ điều tra không phát lệnh thanh toán.
- Nếu gặp quy tắc chưa thống nhất, ghi rõ giả định và ảnh hưởng đến kết quả. Không tự đặt mức dung sai hoặc quy định kế toán.
