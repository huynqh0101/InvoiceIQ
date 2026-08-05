# InvoiceIQ — Nhu cầu điều tra sai lệch hóa đơn

**Đề xuất** — Tiếp tục InvoiceIQ với một mục tiêu đo được. Khi hóa đơn và phiếu nhập kho lệch nhau, kế toán xác định được cần hỏi ai, còn thiếu bằng chứng nào và vì sao hồ sơ chưa thể đóng.

## Bằng chứng thị trường

| Nguồn | Điều xác minh được | Hệ quả cho sản phẩm |
|---|---|---|
| [Microsoft Dynamics 365](https://learn.microsoft.com/en-us/dynamics365/finance/accounts-payable/submit-invoice-workflow-automatically) | Hệ thống có thể thử khớp nhiều phiếu nhận hàng với một dòng hóa đơn qua nhiều lần chạy. | Thử đối soát lại khi có phiếu mới trước khi gọi Agent. |
| [Oracle Financials](https://docs.oracle.com/en/cloud/saas/financials/fappp/matching-invoice-lines.html) | Một PO có thể gắn với nhiều hóa đơn và ngược lại. | Phải biết số lượng đã phân bổ cho hóa đơn trước. |
| [Tipalti](https://tipalti.com/blog/mcp-vs-ai-agents/) | Nhà cung cấp mô tả cách Agent tra cứu PO, phiếu nhận hàng và đề xuất người duyệt. | Điều tra ngoại lệ đã có tiền lệ. Cần đo chất lượng đề xuất và khả năng kiểm tra lại nguồn. |
| [FPT IS và GONSA](https://fpt-is.com/fpt-is-dong-hanh-cung-gonsa-xay-dung-duong-cao-toc-cong-nghe-nganh-duoc/) | FPT IS mô tả việc tự động kiểm tra hóa đơn tại doanh nghiệp Việt Nam. | Có ví dụ triển khai trong nước. Chưa có số liệu độc lập về hiệu quả của Agent trong tình huống này. |

## Giả thuyết cần kiểm chứng

Một báo cáo chỉ rõ chứng từ nào đã thay đổi kể từ lần kiểm tra trước có thể giúp kế toán xử lý nhanh hơn. Các nguồn trên chưa xác nhận mức sẵn sàng chi trả, tần suất gặp lỗi hay thời gian tiết kiệm của InvoiceIQ.

Khi phỏng vấn kế toán, đề nghị mô tả lần gần nhất phải mở lại hóa đơn sau khi kho bổ sung phiếu. Ghi nhận ai phát hiện thay đổi, cách nhận biết phiếu đã dùng, thời gian tìm bằng chứng và điều kiện chuyển người duyệt. Dùng ví dụ đã ẩn dữ liệu nhạy cảm.

Khi thử nghiệm, chia đều hồ sơ tương đương giữa hai cách xem danh sách chứng từ và xem báo cáo dẫn nguồn. Đổi thứ tự giữa người tham gia. Đo thời gian tới quyết định đúng và số lần kết luận đủ hàng khi còn thiếu bằng chứng.

Xem [so sánh các repo](competitor-comparison.md), [phân tích mã nguồn](github-repository-analysis.md), [dữ liệu](dataset-research.md) và [quyết định kỹ thuật đề xuất](technical-decisions.md).
