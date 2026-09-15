# Tra cứu 16 bảng qua ví dụ INV-125

Đọc [bài 1](01-invoice-lifecycle.md) trước khi dùng phần này cùng [sơ đồ quan hệ giữa các bảng](../architecture/database-design.md). Các mã dưới đây là ví dụ minh họa.

## 1. Kế toán tải INV-125

| Bảng | Một dòng đại diện cho | Ví dụ |
|---|---|---|
| users | Một tài khoản | U1 là kế toán, U2 là người duyệt |
| cases | Một hồ sơ xuyên suốt quá trình xử lý | C1 giữ đường dẫn PDF và trạng thái hiện hành |
| invoice_revisions | Một phiên bản dữ liệu đọc từ hóa đơn | V1 của C1 ghi nhà cung cấp, số INV-125 và PO-1024 |
| invoice_lines | Một dòng hàng trong một phiên bản | L1 thuộc V1, mã M01, 1.000 chiếc, đơn giá 2.000.000 đồng |

Nếu kế toán sửa đơn giá do đọc sai PDF, hệ thống tạo V2 cùng các dòng của V2. Nếu kho bổ sung phiếu, nội dung hóa đơn vẫn giữ nguyên V1. Đây là hai thay đổi có ý nghĩa khác nhau.

### Vì sao cần nhiều cách kiểm tra trùng?

Trong [thiết kế dữ liệu](../architecture/database-design.md), bốn bảng phụ nằm ngoài sơ đồ chính. Ba bảng đầu tham gia ngay từ bước tiếp nhận.

| Câu hỏi | Nơi kiểm tra | Cách xử lý |
|---|---|---|
| Client gửi lại yêu cầu sau khi mất kết nối? | requests | Cùng người, thao tác, khóa và nội dung thì trả lại kết quả đã lưu. |
| Hai người tải lên cùng tệp? | cases.file_hash | Ràng buộc UNIQUE giữ một hồ sơ gốc dù hai yêu cầu đến cùng lúc. |
| Hai PDF khác nhau nhưng trùng định danh hóa đơn? | invoice_keys | Giữ hồ sơ thứ hai để kiểm tra, liên kết với hồ sơ gốc. |
| Số hóa đơn khác nhưng cùng nhà cung cấp và PO? | po_claims | Chuyển kiểm tra thủ công vì MVP chưa phân bổ một PO cho nhiều hóa đơn. |

Thử đặt UNIQUE trực tiếp trên bộ nhà cung cấp, ký hiệu và số hóa đơn ở bảng cases. Khi đó, lần tải PDF khác có cùng định danh sẽ bị từ chối ngay lúc lưu. Tách invoice_keys cho phép lưu hồ sơ nghi trùng trong khi chỉ một hồ sơ giữ định danh chính thức. Đây là lý do nghiệp vụ của T12.

## 2. Worker xử lý lần đầu

| Bảng | Một dòng đại diện cho | Ví dụ |
|---|---|---|
| runs | Một lần đối soát tại thời điểm đã chốt | R1 dùng V1 với quy tắc hiện hành |
| jobs | Một việc nền ứng với một lần chạy | Worker A nhận việc của R1, worker B có thể tiếp quản khi hết hạn |
| evidence | Một nguồn hoặc vị trí trong nguồn được lưu cho lần chạy | R1 có hai dòng phiếu GR-01 và GR-02, lần lượt 600 và 350 chiếc |
| match_lines | Kết quả của một dòng hóa đơn trong một lần chạy | R1 và L1 cho chênh lệch 50 chiếc |
| citations | Một liên kết từ nhận định đến bằng chứng | Nhận định về số đã nhập dẫn đến cả hai dòng phiếu |
| tool_calls | Một lượt sử dụng công cụ của Agent | Lượt 1 tìm EMAIL-17 để giải thích lịch giao dự kiến |

Backend tính số lượng đã nhận bằng 600 + 350 = 950. Chênh lệch giá trị là (1.000 − 950) × 2.000.000 = **100.000.000 đồng** trước thuế. Email chỉ làm căn cứ cho ngày giao dự kiến. Nếu bỏ email, chênh lệch vẫn giữ nguyên.

Nếu worker A dừng sau khi đã dùng bốn lượt, worker B nhận lại việc của R1. B chỉ còn hai lượt. Giới hạn gắn với run_id để việc đổi worker không làm mới ngân sách. Số lần nhận việc trong jobs.attempts và số lần gọi công cụ trong tool_calls phục vụ hai mục đích khác nhau.

## 3. Kho bổ sung GR-03

Bảng receipt_events ghi nhận từng phiên bản của mỗi dòng phiếu kho. Nếu cùng sự kiện GR-03 đến hai lần, lần sau không làm tăng số lượng. Khi kế toán chạy lại, hệ thống lưu R2 và liên kết về R1.

| Thuộc tính | R1 | R2 |
|---|---|---|
| Hồ sơ và phiên bản hóa đơn | C1, V1 | C1, V1 |
| Dòng hóa đơn | L1 | L1 |
| Bằng chứng kho | GR-01, GR-02 | GR-01, GR-02, GR-03 |
| Số lượng nhận | 950 | 1.000 |
| Chênh lệch | 50 | 0 |
| Cần Agent | Có | Không |

Khóa UNIQUE(run_id, invoice_line_id) cho phép lưu cả (R1, L1) và (R2, L1), đồng thời ngăn ghi hai kết quả cho (R2, L1). Khi xem R1, truy vấn phải lọc theo R1 thay vì lấy lần chạy mới nhất của C1.

## 4. Người duyệt đóng hồ sơ

Kế toán trình R2. Giả sử hồ sơ lúc trình có version = 7. Người duyệt U2 gửi quyết định cho R2 và phiên bản 7.

- **decisions** lưu quyết định có hiệu lực cho lần trình này. Hai yêu cầu độc lập cùng đóng phiên bản 7 chỉ được tạo một quyết định.
- **audit_events** lưu lịch sử thao tác. Nếu yêu cầu thứ hai bị từ chối do phiên bản đã thay đổi, nhật ký vẫn cần ghi nhận lần thử đó.

Trong ví dụ này, V1 cho biết hóa đơn ghi gì, R2 cho biết kết quả kiểm tra nào đang được xem, còn phiên bản 7 cho biết người duyệt đã xem trạng thái nào của hồ sơ. Khi người duyệt trả lại và kế toán trình lại cùng báo cáo, phiên bản trình mới cho phép lưu quyết định tiếp theo.

## 5. Tự kiểm tra

1. Kho trả về lỗi mạng thay vì danh sách phiếu. R1 có được ghi số lượng nhận bằng 0 không?
2. Worker B tiếp quản công việc, còn worker A gửi kết quả muộn. Hệ thống dựa vào đâu để chọn kết quả hợp lệ?
3. Đơn đặt 1.000 chiếc, hóa đơn ghi 950, kho xác nhận 950, đơn giá khớp. Có cần gọi Agent không?

<details>
<summary>Xem đáp án</summary>

1. Để trống lượng nhận và chênh lệch, ghi lý do lỗi nguồn. Xem T07 và T14.
2. Kiểm tra lease_token đang có hiệu lực và thời hạn giữ việc trong transaction ghi kết quả. Trước khi cập nhật hồ sơ hiện hành, kiểm tra thêm phiên bản của hồ sơ.
3. Bỏ qua Agent. Hóa đơn khớp phần đã nhận, PO còn 50 chiếc. Xem T11.

</details>

Đối chiếu với [các ca nghiệm thu](../PRD.md) trước khi viết migration.
