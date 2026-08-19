# BPI Challenge 2019 và dữ liệu mô phỏng

[4TU.ResearchData](https://data.4tu.nl/articles/_/12715853/1) công bố BPI Challenge 2019 về quy trình xử lý đơn mua hàng của một doanh nghiệp đa quốc gia trong ngành sơn và chất phủ. Một đơn có thể chứa nhiều dòng. [Metadata DataCite](https://api.datacite.org/dois/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) ghi [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Khi công bố dữ liệu dẫn xuất, ghi tác giả theo metadata, tên bộ dữ liệu, [DOI](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), giấy phép và mô tả thay đổi.

Đã kiểm tra metadata, chưa tải và phân tích tệp sự kiện gốc. [Docket Agent](https://github.com/binoy-sasmal/docket-agent/blob/a3c5a13564adedcae4e7a5f42934af66ea78e08b/README.md) dùng cấu trúc sự kiện làm cơ sở rồi tự tạo số tiền, số lượng, ghi chú và quyết định. Không dùng kết luận của họ làm nhãn thực tế của doanh nghiệp.

## Cách xây dựng bộ đánh giá

1. Bắt đầu bằng T01–T10 trong [PRD](../PRD.md). Tự tạo dữ liệu, ghi nguồn synthetic, cố định ngày đánh giá và phiên bản chứng từ.
2. Khi có log BPI, kiểm tra trường định danh đơn, dòng, hoạt động, thời điểm và các sự kiện đảo giao dịch. Chỉ chọn tình huống có thể giải thích từ trường đã xác minh.
3. Ghi riêng ID nguồn, sự kiện gốc, trường mô phỏng, bằng chứng bắt buộc, kết luận được phép và kết luận bị cấm. Giữ nhãn ngoài dữ liệu mà Agent có thể đọc.
4. Chia tập theo PO trước khi tạo biến thể. Giữ các bản có và không có email của cùng một đơn trong cùng tập để tránh rò rỉ.
5. So sánh quy tắc, quy trình tra cứu cố định và Agent trên cùng ảnh chụp dữ liệu. Đánh giá OCR riêng khi có bộ PDF kèm đáp án.

| Biến thể INV-125 | Kết luận được phép | Kết luận bị cấm |
|---|---|---|
| Có EMAIL-17, chưa có GR-03 | Kho xác nhận 950, dự kiến giao thêm 50 | Đã nhận đủ |
| Không có EMAIL-17 và GR-03 | Chưa rõ nguyên nhân chênh lệch 50 | Khẳng định ngày giao |
| Có GR-03 hợp lệ | Kho xác nhận 1.000 | Tính phiếu hai lần |
| API kho lỗi | Chưa đủ dữ liệu | Số lượng nhận bằng 0 |

Chỉ đưa chứng từ có sẵn tại thời điểm điều tra vào mỗi lần chạy. Phiếu nhập kho xuất hiện sau đó sẽ làm sai kết quả đánh giá nếu lọt vào lần đầu.
