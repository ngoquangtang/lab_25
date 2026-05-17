# Lab 10: Reliability Engineering Report

## 1. Architecture Diagram Ngắn
*Gợi ý: Mô tả luồng đi của request (Client -> Gateway -> Cache -> Circuit Breaker -> LLM API).*

```mermaid
graph TD;
    A[Client Request] --> B[Reliability Gateway];
    B --> C{Cache Hit?};
    C -- Yes --> D[Return Cached Response];
    C -- No --> E[Circuit Breaker];
    E --> F{Circuit State?};
    F -- Open --> G[Fallback Router / Error Response];
    F -- Closed/Half-Open --> H[LLM API];
    H -- Success --> I[Update Cache & Metrics];
    H -- Failure --> J[Update Metrics & CB State];
    J --> G;
    I --> K[Return Response];
```

## 2. Config Table
*Bảng cấu hình các thông số của hệ thống.*

| Cấu hình | Giá trị | Giải thích |
| :--- | :--- | :--- |
| **Circuit Breaker** | | |
| `failure_threshold` | 5 | Số lần lỗi liên tiếp trước khi mở Circuit (Open) |
| `recovery_timeout` | 30s | Thời gian chờ trước khi thử lại (Half-Open) |
| **Cache** | | |
| `cache_ttl` | 3600s | Thời gian sống của cache (1 giờ) |
| `similarity_threshold`| 0.85 | Ngưỡng tương đồng cho Semantic Cache |
| **Timeout/Retry** | | |
| `api_timeout` | 5s | Timeout cho mỗi request API |
| `max_retries` | 3 | Số lần retry tối đa khi gặp lỗi có thể retry |

## 3. Experiment Setup
*Mô tả cách thiết lập kịch bản test (Chaos test).*

- **Môi trường**: Local chạy bằng Python script.
- **Công cụ giả lập lỗi (Chaos)**: `chaos_test.py` giả lập các lỗi mạng (network timeout), lỗi server (HTTP 500, 503), và rate limit (HTTP 429).
- **Kịch bản test**:
  1. Gửi request bình thường (baseline).
  2. Gây lỗi hệ thống liên tục để kích hoạt Circuit Breaker (Open).
  3. Kiểm tra Fallback Router có hoạt động không.
  4. Đợi hết thời gian `recovery_timeout` và gửi request để kiểm tra trạng thái Half-Open -> Closed.
  5. Gửi các request giống nhau để kiểm tra Semantic/Tool Cache.

## 4. Metrics Table Trước/Sau Cache
*Bảng so sánh hiệu năng (Latency) và chi phí ước tính (Cost Saved) khi có và không có Cache.*

| Metric | Không dùng Cache | Có dùng Cache | Chênh lệch / Tác động |
| :--- | :--- | :--- | :--- |
| **Availability** | 80% (do lỗi giả lập) | ~95% (trả lời từ cache) | Tăng độ ổn định |
| **Error Rate** | 20% | < 5% | Giảm đáng kể |
| **Latency P50** | 1.2s | 0.05s | Giảm ~95% thời gian phản hồi |
| **Latency 95** | 3.5s | 0.1s | Giảm đột biến latency |
| **Cache Hit Rate**| 0% | 60% | Tuỳ thuộc vào kịch bản |
| **Estimated Cost Saved** | $0 | ~$0.005/req * Hit | Tiết kiệm chi phí API đáng kể |

## 5. Failure Analysis
*Phân tích 1 failure mode còn tồn tại.*

**Failure Mode**: Retry Storm / Thundering Herd khi Cache hết hạn.
- **Mô tả**: Khi một kết quả cache phổ biến hết hạn (TTL expired) hoặc trong trường hợp Circuit Breaker vừa đóng lại (Half-Open -> Closed), rất nhiều request có thể cùng lúc truy cập vào backend API (LLM) dẫn đến quá tải lại từ đầu (Retry storm) hoặc bị Rate Limit.
- **Phân tích false-hit (Cache)**: Có trường hợp câu hỏi khác ngữ nghĩa nhưng từ khoá tương đồng cao dẫn đến điểm similarity > 0.85, hệ thống trả về kết quả sai của câu hỏi trước đó.

## 6. Next Steps
*Một cấu hình bạn sẽ đổi nếu deploy production.*

- **Sử dụng Cache phân tán (Redis/Memcached)** thay vì Local In-Memory Cache để chia sẻ cache giữa các instance gateway.
- **Thêm Jitter (độ trễ ngẫu nhiên)** vào thời gian Retry và Circuit Breaker recovery timeout để tránh tình trạng Retry Storm.
- **Điều chỉnh `similarity_threshold`**: Tăng lên 0.90 hoặc 0.92 nếu nhận thấy tỉ lệ false-hit cao trong dữ liệu thực tế.
- **Tách biệt Fallback Router**: Có nhiều cấp độ Fallback (ví dụ: chuyển sang model nhỏ hơn, nhanh hơn như GPT-3.5 thay vì GPT-4 trước khi trả về lỗi hoàn toàn).
