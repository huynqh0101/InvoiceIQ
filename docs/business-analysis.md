# InvoiceIQ — Phân tích nghiệp vụ đối soát hóa đơn

Tài liệu đi kèm [PRD v0.2](PRD.md). Quy trình dưới đây dùng để mô phỏng một doanh nghiệp và cần được kiểm chứng với kế toán trước khi áp dụng thực tế.

## 1. Quyết định cần hỗ trợ

Khi hóa đơn và kho lệch nhau, kế toán cần xác định có thể trình kết quả đối soát hay phải xin thêm bằng chứng. Phiếu nhập kho xác nhận số lượng đã nhập. Email của nhà cung cấp giải thích lịch giao dự kiến. Chỉ người duyệt mới có quyền đóng hồ sơ điều tra.

| Vai trò | Được thực hiện | Giới hạn |
|---|---|---|
| Kế toán | Tải tệp, sửa dữ liệu đã trích xuất kèm lý do, kiểm tra lại, yêu cầu bổ sung, trình duyệt | Không đóng hồ sơ |
| Người duyệt | Xem bằng chứng và lịch sử, trả lại hoặc đóng bản đang chờ duyệt | Không sửa dữ liệu đầu vào khi duyệt |
| Kho và bộ phận mua hàng | Cung cấp GR, PO và thông tin giao hàng qua nguồn mô phỏng | Không quyết định thay người duyệt |
| Agent | Tra cứu nguồn được cấp quyền và đề xuất bước tiếp theo | Không ghi vào hệ thống nguồn, thay đổi trạng thái hay phê duyệt |

## 2. Các trường hợp sử dụng

| Mã | Điều kiện bắt đầu và thao tác | Kết quả và ngoại lệ | Nghiệm thu |
|---|---|---|---|
| UC01 Tiếp nhận | Kế toán tải PDF, kiểm tra dữ liệu bên cạnh bản gốc | Tạo một hồ sơ. Nếu tệp đã có, mở lại hồ sơ cũ. Tệp nghi trùng, thiếu trường hoặc ngoài phạm vi phải được kiểm tra riêng. | T05, T12, T13, T19 |
| UC02 Đối soát | Dữ liệu đã xác nhận. Backend ghép đúng nhà cung cấp, PO và mã hàng rồi so từng dòng | Hiển thị số liệu và nguồn. Nếu không xác định được dòng tương ứng, dừng tính cho dòng đó và chặn trình duyệt. | T01, T06, T07, T11, T14 |
| UC03 Điều tra | Có sai lệch có thể tính được. Agent tra cứu nguyên nhân và nêu phần chưa rõ | Báo cáo dẫn nguồn. Khi thiếu căn cứ, nêu câu hỏi cần xác minh. Nội dung trong tài liệu chỉ là dữ liệu. | T02, T03, T08, T10, T18 |
| UC04 Đối soát lại | Kế toán nhận chứng từ bổ sung và chạy lại | Giữ báo cáo cũ, chỉ ra dòng thay đổi, vô hiệu hóa yêu cầu duyệt cũ khi dữ liệu thay đổi. | T04, T15, T16 |
| UC05 Xét duyệt | Người duyệt mở đúng phiên bản đã trình | Trả lại kèm lý do hoặc đóng một lần. Ghi người thực hiện, thời điểm và phiên bản. | T09, T17, T20 |

## 3. Luồng nghiệp vụ

~~~mermaid
flowchart TD
    A[Tải hóa đơn] --> B{Cùng tệp đã lưu?}
    B -->|Có| C[Mở hồ sơ hiện có]
    B -->|Không| D{Đủ dữ liệu và thuộc phạm vi?}
    D -->|Không| E[Kiểm tra thủ công]
    D -->|Có| F[Đối soát từng dòng]
    F --> G{Kết quả}
    G -->|Thiếu chứng từ hoặc lỗi nguồn| H[Chờ bổ sung hoặc thử lại]
    G -->|Có sai lệch| I[Agent tìm bằng chứng]
    G -->|Khớp| J[Kế toán xem báo cáo]
    I --> J
    J -->|Cần xác minh| H
    H -->|Có dữ liệu mới| F
    J -->|Đủ điều kiện| K[Trình duyệt]
    K -->|Trả lại kèm lý do| J
    K -->|Duyệt đúng phiên bản| L[Đóng hồ sơ]
~~~

## 4. Chuyển trạng thái và ngoại lệ

Các trạng thái mô tả tiến độ công việc. Kết quả đối soát từng dòng được lưu riêng để tránh nhầm trạng thái đã đóng với kết quả khớp.

| Trạng thái | Điều kiện chuyển tiếp |
|---|---|
| Mới nhận | Chuyển sang kiểm tra thủ công nếu dữ liệu không hợp lệ. Nếu hợp lệ, chạy đối soát. |
| Kiểm tra thủ công | Sau khi kế toán sửa dữ liệu hoặc bổ sung bản hợp lệ, kiểm tra lại từ bước tiếp nhận. Trường hợp nhiều hóa đơn trên một PO tiếp tục xử lý ngoài MVP. |
| Chờ bổ sung | Chỉ ra chứng từ cần tìm, đơn vị phụ trách hoặc nguồn cần thử lại. Không tự coi lỗi kết nối là giao thiếu. |
| Chờ kế toán xem | Nếu hết lượt điều tra hoặc bằng chứng mâu thuẫn, chuyển kiểm tra thủ công. Nếu thiếu thông tin, chọn chờ bổ sung. Nếu đã khớp, cho phép trình duyệt. |
| Chờ duyệt | Người duyệt có thể trả lại hoặc đóng. Nếu có phiên bản mới, rút yêu cầu cũ và chạy lại đối soát. |
| Đã đóng | Giữ lịch sử chỉ đọc. Chưa hỗ trợ mở lại hồ sơ đã đóng trong MVP. |

**Giả định cho bản thử nghiệm** — Chỉ cho trình duyệt khi tất cả dòng đã khớp, không còn nghi trùng và đủ nguồn bắt buộc. Nếu còn chênh lệch, kế toán cần xác minh thêm. Quyền chấp nhận ngoại lệ có sai lệch khác 0 cần được xác nhận với doanh nghiệp.

## 5. Kịch bản INV-125 qua hai lần đối soát

~~~mermaid
sequenceDiagram
    actor K as Kế toán
    participant B as Backend
    participant W as Kho mô phỏng
    participant A as Agent
    actor D as Người duyệt
    K->>B: Xác nhận INV-125 và PO-1024
    B->>W: Lấy các dòng GR đã xác nhận
    W-->>B: GR-01 và GR-02, tổng 950
    B->>A: Điều tra chênh lệch 50 chiếc
    A-->>B: EMAIL-17 nêu lịch giao dự kiến
    B-->>K: Bản 1, cần xác minh với kho
    K->>B: Chạy lại sau khi kho cập nhật
    B->>W: Đọc lại các dòng GR
    W-->>B: Có thêm GR-03, tổng 1000
    B-->>K: Bản 2, chênh lệch bằng 0
    K->>B: Trình bản 2
    D->>B: Xem thay đổi và xác nhận bản 2
    B-->>D: Đóng hồ sơ và lưu quyết định
~~~

| Chỉ tiêu | Bản 1 | Bản 2 |
|---|---:|---:|
| Số lượng trên hóa đơn | 1.000 | 1.000 |
| Số lượng kho xác nhận | 950 | 1.000 |
| Chênh lệch trước thuế | 100.000.000 đồng | 0 đồng |
| Bằng chứng bổ sung | EMAIL-17 về lịch dự kiến | GR-03 xác nhận thêm 50 chiếc |

Ở bản 1, người xem chỉ thấy tài liệu có sẵn tại thời điểm chạy. Khi mở lại bản 1 sau khi có GR-03, hệ thống vẫn phải tái hiện được kết quả ban đầu. Xem [phương pháp tạo dữ liệu](research/dataset-research.md).

## 6. Những điểm cần xác nhận trước khi mở rộng

- Nếu một hóa đơn bao gồm nhiều PO, kế toán phân bổ số lượng và giá trị theo dòng nào?
- Khi phiếu nhập bị hủy hoặc có hàng trả lại sau khi đóng, ai có quyền mở lại hồ sơ?
- Những mức sai lệch nào được chấp nhận, ai chịu trách nhiệm và cần lưu chứng từ gì?
- Đầu vào thực tế là PDF, XML hay dữ liệu đồng bộ từ ERP? Cần lấy mẫu đã ẩn thông tin trước khi chọn cách trích xuất.
