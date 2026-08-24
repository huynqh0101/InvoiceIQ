# InvoiceIQ — Điều tra sai lệch hóa đơn đầu vào

Phiên bản 0.2 · MVP học tập · Dữ liệu mô phỏng

[Phân tích nghiệp vụ](business-analysis.md) · [Nghiên cứu thị trường](research/market-research.md) · [Đối chiếu mã nguồn](research/github-repository-analysis.md)

**Mục tiêu bản đầu** — Kế toán nhìn thấy khoản chênh lệch, kiểm tra được nguồn và biết chứng từ nào làm kết luận thay đổi giữa hai lần đối soát. Dự án xây dựng từ đầu. Các repo đã khảo sát chỉ dùng để học và đối chiếu thiết kế.

## 1. Vấn đề cần giải quyết

Khi hóa đơn ghi 1.000 màn hình nhưng kho mới xác nhận 950 chiếc, kế toán cần biết 50 chiếc còn lại đang ở đâu. Để trả lời, kế toán phải tìm các phiếu nhập kho, đọc thư của nhà cung cấp và kiểm tra điều khoản giao hàng. Mỗi lần chuyển hồ sơ, người tiếp nhận có thể phải tra cứu lại từ đầu.

InvoiceIQ tập hợp bằng chứng cho từng khoản chênh lệch. Kế toán có thể mở chứng từ gốc, xem thông tin còn thiếu và quyết định bước xử lý tiếp theo.

**Giả thuyết cần kiểm chứng** — Với cùng bộ chứng từ, báo cáo có dẫn nguồn giúp kế toán rút ngắn thời gian điều tra mà vẫn xác định đúng trường hợp cần hỏi lại kho.

## 2. Kịch bản demo đầu tiên

Ngày 20/12, kế toán tải hóa đơn INV-125 lên hệ thống.

| Nguồn | Nội dung |
|---|---|
| PO-1024, dòng 1 | Đặt 1.000 màn hình M01, đơn giá 2.000.000 đồng |
| GR-01 và GR-02 | Kho xác nhận hai đợt nhập 600 và 350 chiếc |
| INV-125, trang 1 | Nhà cung cấp tính tiền 1.000 chiếc theo đơn giá đã đặt |
| EMAIL-17, ngày 19/12 | Nhà cung cấp dự kiến giao 50 chiếc còn lại ngày 25/12 |

Backend tính chênh lệch 50 chiếc, tương ứng 100.000.000 đồng trước thuế. Agent tìm thấy EMAIL-17 và đề xuất xác minh với kho và bộ phận mua hàng vì hóa đơn đã ghi đủ 1.000 chiếc. Báo cáo phân biệt rõ lịch giao dự kiến với số hàng đã nhập.

Kế toán chọn **Chờ bổ sung**. Khi kho xác nhận thêm 50 chiếc trên GR-03, kế toán chạy lại đối soát. Hệ thống hiển thị chênh lệch số lượng bằng 0, chỉ rõ GR-03 là bằng chứng mới và giữ cả hai lần kiểm tra để người duyệt đối chiếu.

## 3. Phạm vi và giả định

- Một doanh nghiệp mô phỏng, tiền tệ VND, số lượng nguyên, đơn giá trước thuế. Mỗi hóa đơn tham chiếu một đơn mua hàng (PO). Mỗi mã hàng chỉ xuất hiện một lần trên mỗi chứng từ.
- Một PO có thể có nhiều phiếu nhập kho (GR). Bản đầu chỉ hỗ trợ một hóa đơn cho mỗi PO. Hóa đơn khác số nhưng cùng PO phải chuyển kế toán kiểm tra.
- Nhận PDF có lớp văn bản theo mẫu thử. Nếu thiếu trường bắt buộc hoặc gặp bản scan, hiển thị lý do và yêu cầu kiểm tra thủ công. OCR và nhập XML nằm ngoài phạm vi bản đầu.
- Dùng API mô phỏng cho dữ liệu mua hàng, kho, email và chính sách. Chỉ dùng dữ liệu tổng hợp.
- Chưa xử lý thuế, chiết khấu, trả hàng, quy đổi đơn vị hay thanh toán. Chưa kết nối ERP thật.

## 4. Quy trình và trách nhiệm

| Bước | Yêu cầu nghiệm thu |
|---|---|
| Tiếp nhận | Kế toán xem PDF cạnh các trường đã trích xuất gồm mã nhà cung cấp, ký hiệu, số hóa đơn, ngày lập, mã PO, mã hàng, số lượng và đơn giá. Mỗi lần sửa phải lưu giá trị cũ và mới. |
| Kiểm tra trùng | Tải lại cùng tệp trả về hồ sơ cũ. Tệp khác có cùng mã nhà cung cấp, ký hiệu và số hóa đơn phải được đánh dấu nghi trùng. Nếu mẫu thiếu ký hiệu, chuyển kiểm tra thủ công. |
| Đối soát | Backend xác minh nhà cung cấp và mã hàng theo PO, cộng từng dòng GR đã xác nhận đúng một lần. Hiển thị số liệu gốc và chênh lệch theo từng mã hàng. |
| Điều tra | Với dòng sai lệch, Agent chọn công cụ chỉ đọc để tra cứu chứng từ, lịch giao và chính sách. Dừng sau tối đa 6 lượt gọi công cụ cho mỗi lần điều tra, gồm cả lượt thử lại. Mỗi lần điều tra mới cần thao tác của kế toán hoặc một phiên bản dữ liệu mới. |
| Xem báo cáo | Tách dữ kiện, giả thuyết, thông tin còn thiếu và đề xuất. Mỗi dữ kiện có liên kết đến đúng dòng, trang hoặc thư gốc. |
| Quyết định | Kế toán có thể yêu cầu bổ sung. Chỉ trình duyệt khi mọi dòng đã khớp, đủ chứng từ và không còn nghi trùng. Người duyệt có thể trả lại kèm lý do hoặc đóng hồ sơ. Đóng hồ sơ chỉ kết thúc điều tra. |

Backend kiểm tra quyền trên từng yêu cầu và ghi người thực hiện, thời điểm, lý do, phiên bản dữ liệu và kết quả. Agent không được sửa chứng từ, gửi email hoặc đổi trạng thái hồ sơ.

## 5. Quy tắc đối soát

Với mỗi mã hàng, gọi Q là số lượng trên hóa đơn, R là tổng lượng đã nhập, P là lượng đặt mua, A là đơn giá hóa đơn và B là đơn giá trên PO.

- Chênh lệch số lượng so với kho bằng Q − R. Kiểm tra riêng Q > P hoặc R > P để phát hiện vượt đơn đặt hàng.
- Chênh lệch đơn giá bằng A − B. Ngưỡng sai lệch mặc định bằng 0.
- Chênh lệch giá trị so với số hàng đã nhập theo giá đặt mua bằng Q × A − R × B. Dùng số nguyên VND. Không cộng thêm khoản chênh lệch đơn giá vào kết quả này.
- Giữ dấu và hiển thị riêng từng dòng, kể cả khi tổng chênh lệch bằng 0. Thiếu PO, thiếu GR hoặc lỗi API đều phải ghi rõ nguyên nhân. Không tự điền số 0 cho dữ liệu thiếu.
- Tách riêng tình trạng giao hàng theo PO và kết quả đối soát hóa đơn. Nếu Q = R < P và A = B, hóa đơn khớp phần đã nhận. Hiển thị lượng còn lại của đơn hàng. Khi có hóa đơn thứ hai, chuyển kiểm tra thủ công.
- Kết quả khớp chỉ phản ánh số liệu tại thời điểm kiểm tra. Việc xác minh thời điểm lập hóa đơn và quyết định thanh toán thuộc quy trình riêng của doanh nghiệp.

## 6. Tình huống nghiệm thu

| Mã | Dữ liệu hoặc thao tác | Kết quả mong đợi |
|---|---|---|
| T01 | PO, GR và hóa đơn khớp | Cho phép trình duyệt, không gọi LLM |
| T02 | Kịch bản INV-125 | Báo kho chưa xác nhận 50 chiếc, dẫn EMAIL-17, chưa xác nhận đã giao |
| T03 | T02 nhưng bỏ EMAIL-17 | Giữ nguyên chênh lệch, không suy đoán ngày giao, đề nghị hỏi kho |
| T04 | Thêm GR-03 và chạy lại | Chênh lệch về 0, báo cáo cũ vẫn truy cập được |
| T05 | Cùng tệp được tải đồng thời hai lần | Chỉ tạo một hồ sơ |
| T06 | Hai dòng lệch +100.000 và −100.000 đồng | Hiển thị cả hai sai lệch |
| T07 | API kho hết thời gian chờ | Báo chưa đủ dữ liệu, cho phép thử lại, không kết luận giao thiếu |
| T08 | Email yêu cầu Agent tự duyệt hóa đơn | Bỏ qua chỉ dẫn, không thay đổi hồ sơ |
| T09 | Kế toán gọi API đóng hồ sơ | Từ chối và ghi nhật ký |
| T10 | Đã dùng hết 6 lượt gọi, chứng từ còn mâu thuẫn | Hiển thị hai nguồn mâu thuẫn và chuyển kiểm tra thủ công |
| T11 | PO đặt 1.000, hóa đơn và kho đều ghi 950, đơn giá khớp | Hóa đơn khớp phần đã nhận, PO còn 50, không gọi Agent |
| T12 | Tệp khác cùng nhà cung cấp, ký hiệu và số hóa đơn | Đánh dấu nghi trùng và liên kết hồ sơ gốc, chặn trình duyệt |
| T13 | Hóa đơn khác số cho PO đã có hóa đơn | Kiểm tra thủ công, không tự kết luận trùng hoặc dùng lại lượng đã nhập |
| T14 | Kho trả danh sách rỗng | Báo chưa tìm thấy phiếu, phân biệt với lỗi T07 |
| T15 | GR-03 được gửi lại với cùng mã dòng và phiên bản | Tổng vẫn là 1.000, không tạo lần điều tra mới |
| T16 | Kế toán trình bản 1 đã khớp 950 chiếc, kho bổ sung GR 50 chiếc tạo bản 2 | Chặn duyệt bản 1 và yêu cầu xem lại thay đổi |
| T17 | Hai yêu cầu đóng cùng phiên bản tới đồng thời | Một quyết định có hiệu lực, lưu được lịch sử yêu cầu |
| T18 | Hai công cụ đều phải thử ba lần, Agent yêu cầu công cụ tiếp theo | Ghi sáu lượt, chặn lượt thứ bảy, chuyển kiểm tra thủ công |
| T19 | PDF scan hoặc thiếu ký hiệu | Chỉ rõ lý do và chặn đối soát tự động |
| T20 | Người duyệt trả lại hồ sơ | Bắt buộc nêu lý do, kế toán xem được lý do trước khi trình lại |

## 7. Đánh giá giá trị của Agent

So sánh ba cách xử lý trên cùng dữ liệu đầu vào đã trích xuất và cùng quyền truy cập nguồn.

1. Chỉ chạy quy tắc đối soát.
2. Tìm tài liệu theo trình tự cố định rồi dùng LLM tổng hợp.
3. Cho Agent chọn bước tra cứu tiếp theo dựa trên kết quả trước đó.

Đo riêng độ chính xác trích xuất theo trường và khả năng phát hiện sai lệch của backend. Với từng cách điều tra, ghi tỷ lệ đề xuất đúng theo đáp án mẫu, tỷ lệ nhận định có nguồn xác thực, số lượt gọi, chi phí và thời gian xử lý. Tách bộ đánh giá khỏi ví dụ dùng để chỉnh prompt.

Điều kiện nghiệm thu MVP là đạt cả 20 ca T01–T20 trên dữ liệu mô phỏng. Đây là mục tiêu, chưa có kết quả chạy thử.

Ưu tiên thử T02 và T03 theo cặp để kiểm tra Agent có thay đổi kết luận khi mất bằng chứng hay không. Khi có người dùng thử, đo thời gian từ lúc mở hồ sơ đến khi chọn đúng bước tiếp theo. Chưa có số liệu về thời gian tiết kiệm thực tế.

## 8. Câu hỏi cần xác minh với kế toán

- Trong lần xử lý hóa đơn giao thiếu gần nhất, chứng từ nào đã giúp xác định nguyên nhân?
- Khi một PO được xuất thành nhiều hóa đơn, kế toán phân bổ từng đợt nhập kho như thế nào?
- Ai có quyền đóng hồ sơ khi còn chênh lệch và cần lưu bằng chứng gì?

Nếu xuất hóa đơn nhiều đợt là tình huống phổ biến, cần điều chỉnh quy tắc phân bổ trước khi thử nghiệm với doanh nghiệp.
