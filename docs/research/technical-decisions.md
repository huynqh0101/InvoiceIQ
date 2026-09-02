# Đề xuất kỹ thuật cho InvoiceIQ

Phạm vi hiện hành xem [PRD v0.2](../PRD.md). Phân bổ nhiều hóa đơn trên một PO vẫn là đề xuất mở rộng.

## 1. Chạy đối soát trước khi điều tra

Backend xác thực dữ liệu, tính tiền và số lượng. Nếu khớp, chuyển trình duyệt ngay. Nếu thiếu dữ liệu do lỗi API, báo lỗi và cho phép thử lại. Chỉ gọi một Agent có quyền đọc khi cần tìm bằng chứng bổ sung. Giữ giới hạn 6 lượt gọi công cụ trong PRD, tính cả lần thử lại.

## 2. Lưu bằng chứng theo từng lần chạy

Mỗi lần đối soát lưu thời điểm chốt dữ liệu, phiên bản quy tắc, ID dòng PO, dòng hóa đơn và các dòng GR đã dùng kèm phiên bản. Báo cáo tham chiếu đúng lần chạy. Nếu hồ sơ đã thay đổi lúc duyệt, yêu cầu xem kết quả mới. Agent không có quyền ghi chứng từ hay đóng hồ sơ.

## 3. Chuẩn bị cho giao hàng từng phần

MVP giữ giới hạn một hóa đơn cho mỗi PO. Khi có hóa đơn khác số cho cùng PO, chuyển kiểm tra thủ công theo PRD. Đánh dấu đây là trường hợp ngoài phạm vi, tránh kết luận trùng hóa đơn.

Khi mở rộng, lưu số lượng phân bổ giữa dòng hóa đơn và dòng GR. Ví dụ kho nhận 600 rồi 350 chiếc. Nếu hóa đơn đầu đã dùng 600 chiếc, hóa đơn thứ hai cho 350 chiếc được so với 350 còn lại. Kiểm tra và ghi phân bổ trong cùng transaction để hai yêu cầu đồng thời không dùng lại cùng số hàng.

## 4. Đánh giá trước khi tăng độ phức tạp

Làm trước kịch bản T02 → T03 trên bản sao hồ sơ và T02 → T04 khi có GR mới. Ghi lại số nhận định đúng nguồn, số kết luận thiếu căn cứ, chi phí và thời gian theo từng phương pháp. Kiểm tra riêng điều kiện không ghi trái quyền và không tính trùng.

Nếu quy trình cố định đạt cùng chất lượng với chi phí thấp hơn, giữ quy trình đó cho nhóm ca tương ứng. Hoãn Multi-Agent, OCR đa ngôn ngữ và kết nối ERP thật đến khi có kết quả cho [bộ đánh giá](dataset-research.md).
