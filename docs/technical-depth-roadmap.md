# InvoiceIQ — Lộ trình phát triển chiều sâu kỹ thuật

Hiện tại InvoiceIQ đã có khá nhiều công nghệ và chức năng, nhưng một số phần mới dừng ở mức tích hợp ban đầu. Bây giờ chúng ta cần đào sâu cách chúng hoạt động, xử lý các trường hợp phức tạp và chứng minh hiệu quả bằng thực nghiệm.

Mình sẽ lấy ví dụ trực tiếp từ source code của bạn.

## 1. AI Agent — Từ workflow đến khả năng tự điều tra

Hiện tại Agent đã có LangGraph và MCP, với ba công cụ chính.

```text
read_documents
search_emails
read_policies
```

Mình muốn phát triển thêm các kỹ thuật sau.

| Kỹ thuật | Mục đích |
|---|---|
| Dynamic Planning | Agent tự lập kế hoạch điều tra |
| Adaptive Tool Selection | Lựa chọn công cụ dựa trên bằng chứng vừa tìm được |
| Reflection | Kiểm tra lại kết luận của chính Agent |
| Replanning | Thay đổi kế hoạch khi thiếu dữ liệu |
| Confidence Calibration | Đánh giá mức độ tin cậy dựa trên kết quả thực nghiệm |
| Durable Execution | Tiếp tục điều tra sau khi tiến trình bị gián đoạn |
| Human-in-the-loop | Tạm dừng và tiếp tục Agent sau khi con người bổ sung thông tin |

Ví dụ, khi phát hiện thiếu 50 sản phẩm, Agent có thể thực hiện quy trình sau.

```mermaid
flowchart TD
    A[Phát hiện thiếu 50 sản phẩm] --> B[Kiểm tra lịch sử nhập kho]
    B --> C[Tìm kiếm email]
    C --> D{Đủ bằng chứng?}
    D -->|Chưa| E[Tra cứu hợp đồng]
    E --> F[Kiểm tra chính sách]
    F --> G{Thông tin mâu thuẫn?}
    G -->|Có| H[Yêu cầu con người xác minh]
    G -->|Không| I[Tổng hợp kết luận]
    D -->|Có| I
    H --> J[Nhận thông tin bổ sung]
    J --> B
    I --> K[Kiểm chứng bằng chứng]
    K --> L[Đề xuất xử lý]
```

Điều bạn sẽ học được là cách thiết kế một Agent có khả năng thích ứng với tình huống thực tế.

## 2. RAG — Đây là phần mình muốn bạn đầu tư nhất

Hiện tại trong [knowledge.py](../backend/app/knowledge.py), bạn đã có nền tảng tìm kiếm nhưng vẫn sử dụng hashing embedding 64 chiều và chưa kết nối đầy đủ với luồng Agent.

Mình muốn xây dựng một RAG pipeline hoàn chỉnh.

```mermaid
flowchart LR
    A[PDF / Contract / Policy] --> B[Document Parsing]
    B --> C[Chunking]
    C --> D[Embedding Model]
    D --> E[(PostgreSQL + pgvector)]

    F[Agent Query] --> G[Query Rewriting]
    G --> H[Vector Search]
    G --> I[Full Text Search]
    E --> H
    E --> I
    H --> J[Reciprocal Rank Fusion]
    I --> J
    J --> K[Reranking]
    K --> L[Context Selection]
    L --> M[Agent + Citations]
```

### Những kiến thức cần học

| Kỹ thuật | Nội dung |
|---|---|
| Chunking | Fixed-size, Recursive, Semantic, Structure-aware |
| Embedding | BGE-M3 hoặc multilingual-e5 |
| Vector Database | pgvector, HNSW, IVFFlat |
| Full-text Search | PostgreSQL tsvector, tsquery |
| Hybrid Search | Kết hợp keyword và semantic search |
| RRF | Hợp nhất kết quả tìm kiếm |
| Reranking | Cross-Encoder |
| Metadata Filtering | Lọc theo nhà cung cấp, thời gian, loại tài liệu |
| Citation | Trích dẫn đúng trang và điều khoản |
| Retrieval Evaluation | Recall@K, MRR, nDCG |

Ví dụ Agent cần trả lời câu hỏi sau.

> Nhà cung cấp có được phép giao hàng thiếu 5% so với đơn đặt hàng không?

Hệ thống cần tìm đúng hợp đồng, đúng phiên bản, đúng thời gian hiệu lực và đúng điều khoản để trả lời.

Bạn đã có kinh nghiệm GraphRAG từ đồ án tốt nghiệp nên đây là hướng rất phù hợp để phát triển tiếp.

## 3. Agent Memory — Bộ nhớ thông minh

Hiện tại bạn đã có Supplier Memory để lấy lịch sử xử lý của nhà cung cấp.

Mình đề xuất phân chia thành ba loại bộ nhớ.

| Loại | Nội dung | Công nghệ có thể dùng |
|---|---|---|
| Short-term Memory | Trạng thái phiên điều tra hiện tại | LangGraph State |
| Episodic Memory | Các vụ việc từng xử lý trước đây | PostgreSQL |
| Semantic Memory | Kiến thức và kinh nghiệm đã xác minh | pgvector |

Ví dụ giả lập về lịch sử nhà cung cấp.

> Nhà cung cấp ABC từng có 8 lần giao hàng thiếu trong 6 tháng, trong đó 7 lần giao bổ sung trong vòng 3 ngày.

Agent có thể sử dụng thông tin này để đề xuất hướng điều tra. Tuy nhiên, lịch sử không được dùng để tự kết luận nguyên nhân của hóa đơn hiện tại.

Bạn cũng cần học thêm các chủ đề sau.

- Memory retrieval.
- Memory isolation.
- Memory consolidation.
- Memory expiration.
- Memory poisoning prevention.

## 4. Evaluation — Chứng minh Agent thực sự tốt

Đây là phần mình nghĩ có thể giúp bạn nổi bật khi phỏng vấn.

Hiện tại bạn có 25 golden cases và kết quả 100% trên bộ kiểm thử offline theo tiêu chí chấm hiện tại. Kết quả này chưa cho biết độ chính xác của LLM thực tế. Xem [báo cáo đánh giá](eval-report.md).

Mình muốn nâng cấp thành một hệ thống thực nghiệm đầy đủ hơn.

### So sánh các phương pháp

| Phương pháp | Mục tiêu nghiên cứu |
|---|---|
| Rule-based | Baseline |
| LLM Zero-shot | Khả năng suy luận khi không có công cụ |
| LLM + RAG | Giá trị của truy xuất tri thức |
| Single Agent | Giá trị của Tool Calling |
| Agent + Memory | Giá trị của bộ nhớ |
| Multi-Agent | Giá trị của việc phân chia trách nhiệm |

### Bộ chỉ số đánh giá

| Metric | Đánh giá |
|---|---|
| Task Success Rate | Hoàn thành đúng nhiệm vụ |
| Tool Selection Accuracy | Chọn đúng công cụ |
| Tool Argument Accuracy | Truyền đúng tham số |
| Faithfulness | Kết luận có bám sát bằng chứng |
| Citation Precision | Trích dẫn có chính xác |
| Evidence Recall | Có bỏ sót bằng chứng quan trọng |
| Hallucination Rate | Tỷ lệ thông tin không có căn cứ |
| Cost per Investigation | Chi phí mỗi lần điều tra |
| P95 Latency | Thời gian xử lý |
| Human Intervention Rate | Tỷ lệ cần con người hỗ trợ |

Mục tiêu là bạn có thể trả lời được câu hỏi sau.

> Việc sử dụng Agent giúp cải thiện bao nhiêu phần trăm hiệu quả so với workflow thông thường và chi phí phải đánh đổi là bao nhiêu?

## 5. Backend Engineering — Đào sâu khả năng vận hành

Phần Backend của bạn hiện tại đã khá tốt. Mình muốn tiếp tục phát triển những kỹ thuật sau.

| Kỹ thuật | Bài toán áp dụng |
|---|---|
| SQLAlchemy 2.0 | Quản lý persistence và transaction |
| Connection Pooling | Quản lý kết nối database |
| Optimistic Locking | Tránh duyệt nhầm phiên bản |
| Transactional Outbox | Đồng bộ sự kiện nghiệp vụ |
| Dead Letter Queue | Quản lý job thất bại |
| Exponential Backoff | Retry khi dịch vụ bên ngoài lỗi |
| Circuit Breaker | Kiểm soát lỗi dây chuyền |
| Redis Caching | Giảm truy vấn lặp lại |
| SSE Streaming | Theo dõi tiến trình Agent |
| Load Testing | Đánh giá khả năng chịu tải bằng k6 |

Ví dụ, hãy thử đặt ra các tình huống sau.

- 1.000 hóa đơn được upload đồng thời thì sao?
- Worker bị crash khi Agent đang điều tra thì sao?
- LLM provider mất kết nối trong 5 phút thì sao?
- Hai người cùng phê duyệt một hóa đơn thì sao?
- Một email mới xuất hiện trong lúc Agent đang phân tích thì sao?

Một số tình huống bạn đã xử lý được. Phần còn lại cần kiểm thử và đo lường.

## 6. Document Intelligence — Xử lý chứng từ thực tế hơn

Hiện tại hệ thống đã xử lý PDF có lớp văn bản và XML theo định dạng hỗ trợ.

Mình muốn nâng cấp thêm các khả năng sau.

- OCR hóa đơn scan.
- Nhận dạng bảng biểu.
- Hóa đơn nhiều trang.
- Hóa đơn có layout khác nhau.
- Hóa đơn tiếng Việt, Anh và Nhật.
- Vision Language Model.
- Confidence Score cho từng trường.
- Human Correction Workflow.

Ví dụ giao diện trích xuất với độ tin cậy minh họa.

| Trường dữ liệu | Giá trị | Confidence minh họa |
|---|---|---:|
| Invoice Number | INV-2026-001 | 99% |
| Supplier | ABC Company | 98% |
| Total Amount | 100.000.000 VNĐ | 96% |
| Tax Code | 0101234567 | 72% |
| Invoice Date | 20/12/2026 | 65% |

Những trường có độ tin cậy thấp sẽ được yêu cầu kiểm tra trước khi đối soát.

## 7. Observability — Quan sát AI hoạt động

Bạn đã có tích hợp Langfuse. Bước tiếp theo là sử dụng nó để phân tích hiệu quả thực tế.

Ví dụ một trace minh họa.

```text
Investigation INV-125               8.42s
│
├── Document Extraction             1.20s
├── Matching Engine                 0.03s
├── Planning Agent                  1.82s
├── MCP: search_emails              0.25s
├── MCP: search_contracts           0.31s
├── Hybrid Retrieval                0.52s
├── Reranking                       0.69s
├── Evidence Verification           1.45s
└── Report Generation               2.15s

Input tokens:   4,280
Output tokens:    860
Cost:           $0.012
```

Các số liệu trên chỉ để minh họa. Khi triển khai, chúng ta sẽ đo bằng dữ liệu thực tế.

## 8. Thứ tự mình khuyên bạn phát triển tiếp

Vì bạn đang muốn chuyên sâu về AI Agent, mình sẽ ưu tiên như sau.

| Thứ tự | Hạng mục | Thời gian dự kiến |
|---|---|---|
| 1 | Hoàn thiện RAG Pipeline | 1–2 tuần |
| 2 | Kết nối và thực nghiệm LLM thật | 3–5 ngày |
| 3 | Agent Planning & Durable Execution | 1 tuần |
| 4 | Agent Memory | 3–5 ngày |
| 5 | Evaluation Framework chuyên sâu | 1–2 tuần |
| 6 | Document Intelligence & OCR | 1 tuần |
| 7 | Backend Reliability & Performance | 1 tuần |
| 8 | Observability & E2E Testing | 3–5 ngày |

Thời gian ước tính khoảng 7–10 tuần nếu làm ngoài giờ. Chưa bao gồm IaC và AWS theo yêu cầu của bạn.

## Quan trọng nhất đối với bạn

Mình muốn bạn tập trung vào **ba câu hỏi kỹ thuật** trong dự án này.

1. **Retrieval** — Làm thế nào để AI tìm đúng thông tin cần thiết giữa hàng nghìn tài liệu?
2. **Reasoning & Action** — Làm thế nào để Agent lựa chọn hành động tiếp theo dựa trên thông tin vừa thu thập?
3. **Reliability** — Làm thế nào để chứng minh kết luận của Agent đáng tin cậy, kiểm soát được chi phí và hoạt động ổn định khi xảy ra lỗi?

Nếu bạn làm chủ được ba vấn đề này, InvoiceIQ sẽ là một dự án rất có giá trị để ứng tuyển **Applied AI Engineer hoặc Agentic AI Engineer có nền tảng Backend**.
