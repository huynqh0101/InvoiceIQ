# Phân tích mã nguồn bốn dự án

Đọc mã và test tại các commit bên dưới. Chưa chạy ứng dụng hoặc test của bên thứ ba. Các liên kết cố định phiên bản để có thể kiểm tra lại.

## 1. Docket Agent

[Chính sách](https://github.com/binoy-sasmal/docket-agent/blob/a3c5a13564adedcae4e7a5f42934af66ea78e08b/src/docket/policy.py) tách dữ liệu đầu vào, ngưỡng và quyết định. [Bộ đánh giá](https://github.com/binoy-sasmal/docket-agent/blob/a3c5a13564adedcae4e7a5f42934af66ea78e08b/src/docket/eval_harness.py) kiểm tra cả trình tự xử lý lẫn nguồn trích dẫn. [Tệp nhãn](https://github.com/binoy-sasmal/docket-agent/blob/a3c5a13564adedcae4e7a5f42934af66ea78e08b/evals/golden/day3_labels.json) có 30 phần tử trong trường labels. [Test phê duyệt](https://github.com/binoy-sasmal/docket-agent/blob/a3c5a13564adedcae4e7a5f42934af66ea78e08b/tests/test_approval_memory.py) kiểm tra việc tạm dừng, tiếp tục, cấm tự duyệt và ngăn ghi bộ nhớ khi chưa được duyệt.

Áp dụng cho InvoiceIQ bằng cách lưu mã dòng chứng từ cùng từng nhận định. Kiểm tra thêm giá trị tại dòng được dẫn. Trích đúng mã PO vẫn có thể đi kèm số lượng sai.

## 2. Autonomous Procure-to-Pay Exception Handler

[Orchestrator](https://github.com/anil-ibm/Autonomous-Procure-to-Pay-Exception-Handler/blob/b91d157affda06074fdca5a526ca15c35f7a0ad3/orchestrator.py#L53-L82) đọc hóa đơn, đối chiếu ERP rồi rẽ nhánh sang kết thúc hoặc phân loại và xử lý. [Lớp ERP](https://github.com/anil-ibm/Autonomous-Procure-to-Pay-Exception-Handler/blob/b91d157affda06074fdca5a526ca15c35f7a0ad3/mcp_servers/erp_mcp.py) có cả hàm đọc PO, GR và hàm ghi hóa đơn. Orchestrator import trực tiếp đối tượng Python. Riêng tên lớp chưa chứng minh khả năng tương tác qua giao thức MCP với client độc lập.

[Script trích xuất PDF](https://github.com/anil-ibm/Autonomous-Procure-to-Pay-Exception-Handler/blob/b91d157affda06074fdca5a526ca15c35f7a0ad3/test_pdf_extraction.py) dùng một đường dẫn cụ thể và in kết quả. Với InvoiceIQ, cần so sánh từng trường với đáp án cố định và kiểm tra cả tệp thiếu trường. Chỉ cấp công cụ đọc cho Agent.

## 3. Procurement Exception Triage Agent

[Vòng lặp Agent](https://github.com/rupeshpanda/procurement-exception-triage-agent/blob/a9841201e477dfd031c6f5d717716a76359e7efd/src/agent/orchestrator.ts) phát sự kiện trong quá trình chạy, kiểm tra trước khi gọi công cụ và phân loại lỗi có thể thử lại. [Test streaming](https://github.com/rupeshpanda/procurement-exception-triage-agent/blob/a9841201e477dfd031c6f5d717716a76359e7efd/tests/streamingAndUsage.test.ts) kiểm tra thứ tự sự kiện, tổng token, chi phí mô phỏng và từ chối phê duyệt thanh toán.

Áp dụng bằng cách lưu mã lần chạy, thứ tự, tên công cụ, trạng thái và độ trễ. Hiển thị chi phí chưa có dữ liệu riêng với chi phí bằng 0. Tránh ghi nguyên email vào nhật ký.

## 4. Invoice Reconciliation Engine

[ReceiptVerifier](https://github.com/kingsleyonoh/invoice-reconciliation-engine/blob/d738fa37d8816cdda6b8feda3838f8c4264a01b1/src/main/kotlin/com/klevar/invoicerecon/matching/ReceiptVerifier.kt#L48-L95) cộng số lượng nhiều dòng nhận hàng theo dòng PO, chọn một ID đại diện và kiểm tra ngày nhận muộn nhất. [Test](https://github.com/kingsleyonoh/invoice-reconciliation-engine/blob/d738fa37d8816cdda6b8feda3838f8c4264a01b1/src/test/kotlin/com/klevar/invoicerecon/matching/ReceiptVerifierTest.kt) bao gồm nhiều phiếu, thiếu phiếu, sai ngày và dung sai.

InvoiceIQ cần lưu tất cả dòng GR góp vào phép tính. Khi có nhiều hóa đơn, phải kiểm tra phần đã phân bổ trước khi cộng. Nhận xét này chỉ áp dụng cho đoạn mã đã đọc, chưa đánh giá toàn bộ hệ thống.

## Phạm vi tái sử dụng

[Invoice Reconciliation Engine](https://github.com/kingsleyonoh/invoice-reconciliation-engine/blob/d738fa37d8816cdda6b8feda3838f8c4264a01b1/LICENSE) có tệp AGPL v3. Chưa thấy tệp LICENSE ở thư mục gốc ba repo còn lại. Chỉ tham khảo thiết kế, tự viết mã và dữ liệu kiểm thử. Giấy phép dữ liệu BPI được kiểm tra riêng.

## Lần theo luồng thực thi và các ca kiểm thử đề xuất

Các nhận xét sau dựa trên lời gọi hàm và điều kiện rẽ nhánh tại phiên bản đã liên kết. Các ca IQ bên dưới dành cho InvoiceIQ, chưa chạy trên repo tham khảo.

### Đối soát trước khi quyết định

**Autonomous P2P.** [Orchestrator](https://github.com/anil-ibm/Autonomous-Procure-to-Pay-Exception-Handler/blob/b91d157affda06074fdca5a526ca15c35f7a0ad3/orchestrator.py#L247-L301) gọi `erp_agent.match_invoice`. Sau khi tìm được nhà cung cấp và PO, [nhánh xét tổng tiền](https://github.com/anil-ibm/Autonomous-Procure-to-Pay-Exception-Handler/blob/b91d157affda06074fdca5a526ca15c35f7a0ad3/agents/erp_agent.py#L123-L162) so sánh hóa đơn với tổng PO. Nếu chênh lệch từ −10% đến +5% và giá trị hóa đơn tối đa 300.000 INR, nhánh này trả về `auto_approved=True`. Hàm `should_classify` chuyển thẳng sang `finalize`.

Repo có [hàm đối soát ba bên](https://github.com/anil-ibm/Autonomous-Procure-to-Pay-Exception-Handler/blob/b91d157affda06074fdca5a526ca15c35f7a0ad3/mcp_servers/erp_mcp.py#L215-L256) nhưng nhánh vừa nêu không gọi hàm này để kiểm tra số lượng thực nhận. Vì vậy, khi tổng tiền bằng nhau, vẫn cần một kiểm tra độc lập cho chứng từ kho. Các ngưỡng INR là cấu hình riêng của ví dụ.

**Invoice Reconciliation Engine.** [MatchingEngine](https://github.com/kingsleyonoh/invoice-reconciliation-engine/blob/d738fa37d8816cdda6b8feda3838f8c4264a01b1/src/main/kotlin/com/klevar/invoicerecon/matching/MatchingEngine.kt#L172-L203) ghép dòng hóa đơn với dòng PO, gọi ReceiptVerifier cho từng dòng ghép được, rồi tính điểm tin cậy và danh sách sai lệch riêng. [DiscrepancyDetector](https://github.com/kingsleyonoh/invoice-reconciliation-engine/blob/d738fa37d8816cdda6b8feda3838f8c4264a01b1/src/main/kotlin/com/klevar/invoicerecon/matching/DiscrepancyDetector.kt#L33-L65) so số lượng hóa đơn với PO. Trong vòng lặp duyệt kết quả nhập kho, hàm này thêm cảnh báo khi thiếu phiếu. Trường hợp đã có phiếu nhưng chưa nhận đủ cần được biểu diễn rõ trong InvoiceIQ, kể cả khi hóa đơn khớp PO.

Với INV-125, giao diện cần hiển thị đồng thời hai kết quả. Hóa đơn khớp đơn đặt hàng 1.000 chiếc. Kho mới xác nhận 950 chiếc, còn chênh 50 chiếc. Nếu hệ thống kho không phản hồi, kết quả thứ hai phải là chưa xác định.

### Giới hạn số lần gọi công cụ

**Procurement Triage.** [Vòng lặp](https://github.com/rupeshpanda/procurement-exception-triage-agent/blob/a9841201e477dfd031c6f5d717716a76359e7efd/src/agent/orchestrator.ts#L105-L210) duyệt các yêu cầu công cụ của mô hình, kiểm tra quyền trước khi gọi, sau đó xử lý thử lại. [Chính sách retry](https://github.com/rupeshpanda/procurement-exception-triage-agent/blob/a9841201e477dfd031c6f5d717716a76359e7efd/src/errors/retryPolicy.ts) chỉ cho phép thử lại lỗi tạm thời tối đa hai lần. [Test xử lý lỗi](https://github.com/rupeshpanda/procurement-exception-triage-agent/blob/a9841201e477dfd031c6f5d717716a76359e7efd/tests/errorHandling.test.ts) có cả lỗi xác thực dữ liệu và lỗi tạm thời.

Một lần mô hình trả lời có thể yêu cầu nhiều công cụ. Một yêu cầu có thể phát sinh ba lần gọi thực tế. Để giữ giới hạn sáu lượt của PRD, InvoiceIQ cần trừ một lượt ngay trước mỗi lần gửi yêu cầu, kể cả lần thử lại. Nếu gọi song song, phải cấp lượt cho từng yêu cầu bằng thao tác nguyên tử. Khi hết lượt, dừng và trả về phần bằng chứng đã xác minh.

### Phê duyệt khi người dùng gửi lại yêu cầu

**Docket Agent.** [Đồ thị LangGraph](https://github.com/binoy-sasmal/docket-agent/blob/a3c5a13564adedcae4e7a5f42934af66ea78e08b/src/docket/graph/langgraph_app.py#L230-L235) đi từ điều tra qua đối soát, kiểm tra chính sách, đề xuất rồi mới đến phê duyệt. [Nút phê duyệt](https://github.com/binoy-sasmal/docket-agent/blob/a3c5a13564adedcae4e7a5f42934af66ea78e08b/src/docket/graph/langgraph_app.py#L161-L180) tạm dừng bằng interrupt. Khi tiếp tục, phần trước điểm dừng có thể chạy lại. [Mã ghi nhận quyết định](https://github.com/binoy-sasmal/docket-agent/blob/a3c5a13564adedcae4e7a5f42934af66ea78e08b/src/docket/approval.py#L54-L150) ghép mã luồng với dấu nhận diện nội dung đề xuất để tránh ghi bộ nhớ hai lần. [Test phát lại](https://github.com/binoy-sasmal/docket-agent/blob/a3c5a13564adedcae4e7a5f42934af66ea78e08b/tests/test_durable_workflow.py#L88-L103) kiểm tra cả kết quả và sự kiện bỏ qua yêu cầu trùng.

InvoiceIQ cần phân biệt gửi lại cùng quyết định với duyệt nhầm phiên bản cũ. Trong một transaction, kiểm tra quyền và phiên bản hồ sơ, ghi quyết định cùng nhật ký. Yêu cầu trùng trả lại kết quả đã lưu. Nếu có GR mới làm thay đổi báo cáo, yêu cầu người duyệt xem phiên bản mới trước khi quyết định.

### Ca kiểm thử bổ sung cho bản thử nghiệm

| Mã | Dữ liệu và thao tác | Kết quả cần kiểm tra |
|---|---|---|
| IQ-01 | PO và hóa đơn đều 1.000 chiếc cùng đơn giá, kho nhận 950 | Khớp PO, lệch kho 50. Mở điều tra, không tự duyệt. |
| IQ-02 | API kho trả danh sách rỗng, sau đó thử riêng trường hợp timeout | Phân biệt chưa tìm thấy phiếu với chưa truy cập được kho. Không gán số thực nhận bằng 0. |
| IQ-03 | Hai công cụ lần lượt thành công ở lần gọi thứ ba, mô hình yêu cầu thêm một công cụ | Ghi đủ sáu lượt, chặn lượt thứ bảy và chuyển người xem xét. |
| IQ-04 | Hai yêu cầu xác nhận cùng quyết định đến đồng thời | Chỉ một lần đổi trạng thái và một bản ghi quyết định có hiệu lực. |
| IQ-05 | Người duyệt mở báo cáo thiếu 50 chiếc, kho bổ sung GR-03, hồ sơ đã được tính lại trước khi bấm duyệt | Giữ báo cáo cũ để tra cứu, yêu cầu xem báo cáo mới và không áp dụng quyết định cũ. |
