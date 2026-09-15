# Bài 1 — Vì sao một hóa đơn có hai kết quả kiểm tra?

Giả sử bạn là kế toán. Công ty đặt mua 1.000 màn hình, giá 2 triệu đồng mỗi chiếc. Nhà cung cấp gửi hóa đơn INV-125 tính tiền đủ 1.000 chiếc.

**Bạn cần biết kho đã xác nhận nhận đủ hàng chưa.** Để trả lời, bạn so sánh ba loại giấy tờ. Công việc này gọi là *đối soát*.

| Giấy tờ | Ai lập? | Bạn đọc được gì vào ngày 20/12? |
|---|---|---|
| Đơn đặt hàng (PO) | Phòng mua hàng | Công ty đặt 1.000 chiếc |
| Hóa đơn (Invoice) | Nhà cung cấp | Nhà cung cấp tính tiền 1.000 chiếc |
| Phiếu nhập kho (GR) | Nhân viên kho | Phiếu đầu ghi 600 chiếc, phiếu sau ghi 350 chiếc |

## Ngày 20/12 — Có nên kết luận nhà cung cấp giao thiếu?

Kho mới ghi nhận 600 + 350 = **950 chiếc**. Hóa đơn tính tiền nhiều hơn số kho đã ghi nhận 50 chiếc, tương ứng 100 triệu đồng.

Bạn chưa biết 50 chiếc đó đang ở đâu. Có thể hàng chưa đến, cũng có thể hàng đã đến nhưng kho chưa cập nhật phiếu.

InvoiceIQ chia việc như sau.

- **Backend** cộng số lượng trên hai phiếu và tính chênh lệch 50 chiếc.
- **AI Agent** tìm thấy email nhà cung cấp hẹn giao thêm 50 chiếc vào ngày 25/12. Đây là lịch dự kiến.
- **Kế toán** chọn “Chờ bổ sung” và hỏi kho để xác minh.

## Ngày 25/12 — Kho gửi thêm một phiếu

Phiếu mới ghi nhận thêm 50 chiếc. Bạn mở lại chính hóa đơn INV-125 và bấm “Kiểm tra lại”. Màn hình lịch sử sẽ hiển thị hai dòng như sau.

| Lần kiểm tra | Hóa đơn ghi | Kho đã xác nhận | Còn chênh |
|---|---:|---:|---:|
| 20/12 | 1.000 | 950 | 50 |
| 25/12 | 1.000 | 1.000 | 0 |

Bây giờ bạn có thể trình kết quả cho người duyệt. Nếu sau này có người hỏi “Vì sao ngày 20/12 hồ sơ phải chờ?”, dòng đầu tiên chính là câu trả lời.

## Nếu tự viết phần mềm, bạn sẽ lưu hai dòng này ở đâu?

Hãy hình dung hai trang tính Excel. Trang đầu ghi thông tin hóa đơn. Trang thứ hai ghi lịch sử kiểm tra. Mỗi lần kiểm tra lại, bạn thêm một dòng vào trang thứ hai. Nếu ghi đè 950 thành 1.000, bạn sẽ mất dấu lý do hồ sơ từng phải chờ.

Trong thiết kế InvoiceIQ, trước hết bạn chỉ cần hiểu ba tên bảng.

| Bảng | Mỗi dòng lưu gì? | Ví dụ này có bao nhiêu dòng? |
|---|---|---|
| `cases` | Một hồ sơ kế toán đang xử lý | 1 hồ sơ cho INV-125 |
| `invoice_revisions` | Một phiên bản thông tin đọc từ hóa đơn | 1 phiên bản vì hóa đơn giữ nguyên |
| `runs` | Một lần hệ thống kiểm tra hồ sơ | 2 lần, ngày 20/12 và 25/12 |

Bảng `match_lines` lưu chi tiết kết quả từng mặt hàng của mỗi lần kiểm tra. Vì hóa đơn chỉ có một mặt hàng, mỗi lần kiểm tra có một dòng kết quả.

**Điều cần nhớ** — Kho bổ sung phiếu làm thay đổi kết quả kiểm tra. Nội dung hóa đơn vẫn giữ nguyên.

## Thử đổi một chi tiết

Nếu ngày 25/12 chỉ có email hẹn giao, kho chưa gửi phiếu thứ ba, bạn sẽ ghi 950 hay 1.000 vào cột “Kho đã xác nhận”?

<details>
<summary>Xem đáp án</summary>

Vẫn ghi **950**. Email giúp giải thích vì sao có thể còn hàng đang giao. Để cập nhật số lượng đã nhập, hệ thống cần phiếu xác nhận từ kho.

</details>

Bạn có thể dừng bài 1 ở đây. Khi muốn xem cách hệ thống xử lý tải trùng, chạy lại và phê duyệt, hãy mở [phần tra cứu 16 bảng](01-invoice-reference.md).
