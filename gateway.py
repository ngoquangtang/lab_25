import pybreaker
from cachetools import TTLCache
import time
import random
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MetricsCollector:
    def __init__(self):
        self.total_requests = 0
        self.failed_requests = 0
        self.cache_hits = 0
        self.latencies = []
        self.fallback_successes = 0
        self.circuit_open_count = 0
        self.estimated_cost_saved = 0.0

    def record_request(self):
        self.total_requests += 1

    def record_failure(self):
        self.failed_requests += 1

    def record_cache_hit(self):
        self.cache_hits += 1
        # Giả định mỗi request tốn 0.005$
        self.estimated_cost_saved += 0.005

    def record_latency(self, latency):
        self.latencies.append(latency)

    def record_fallback_success(self):
        self.fallback_successes += 1
        
    def record_circuit_open(self):
        self.circuit_open_count += 1

    def get_metrics(self):
        import numpy as np
        if not self.latencies:
            latencies = [0]
        else:
            latencies = self.latencies
            
        p50 = np.percentile(latencies, 50)
        p95 = np.percentile(latencies, 95)
        p99 = np.percentile(latencies, 99)
        
        availability = ((self.total_requests - self.failed_requests + self.fallback_successes) / self.total_requests * 100) if self.total_requests > 0 else 100
        error_rate = (self.failed_requests / self.total_requests * 100) if self.total_requests > 0 else 0
        cache_hit_rate = (self.cache_hits / self.total_requests * 100) if self.total_requests > 0 else 0
        fallback_success_rate = (self.fallback_successes / self.failed_requests * 100) if self.failed_requests > 0 else 0

        return {
            "total_requests": self.total_requests,
            "availability_percent": availability,
            "error_rate_percent": error_rate,
            "latency_p50_s": p50,
            "latency_p95_s": p95,
            "latency_p99_s": p99,
            "cache_hit_rate_percent": cache_hit_rate,
            "fallback_success_rate_percent": fallback_success_rate,
            "circuit_open_count": self.circuit_open_count,
            "estimated_cost_saved_usd": self.estimated_cost_saved
        }


# Listener to track circuit breaker events
class MetricsListener(pybreaker.CircuitBreakerListener):
    def __init__(self, metrics):
        self.metrics = metrics

    def state_change(self, cb, old_state, new_state):
        logger.warning(f"Circuit Breaker state changed from {old_state.name} to {new_state.name}")
        if new_state.name == "open":
            self.metrics.record_circuit_open()


class ReliabilityGateway:
    def __init__(self):
        self.metrics = MetricsCollector()
        
        # Semantic/Tool cache: TTL 3600s, max 1000 items
        self.cache = TTLCache(maxsize=1000, ttl=3600)
        
        # Circuit Breaker: mở sau 3 lỗi liên tiếp, phục hồi sau 5s
        self.breaker = pybreaker.CircuitBreaker(
            fail_max=3,
            reset_timeout=5,
            listeners=[MetricsListener(self.metrics)]
        )

    def generate_response_backend(self, prompt, chaos_mode=False):
        """Giả lập gọi API backend với khả năng xảy ra lỗi"""
        if chaos_mode:
            rand = random.random()
            if rand < 0.4:
                # 40% cơ hội lỗi 500
                time.sleep(0.5)
                raise Exception("Backend HTTP 500 Internal Server Error")
            elif rand < 0.6:
                # 20% cơ hội timeout
                time.sleep(2.0)
                raise Exception("Backend Timeout HTTP 408")
        
        # Giả lập xử lý thành công tốn thời gian
        time.sleep(random.uniform(0.1, 0.5))
        return f"Response for '{prompt}' from backend."

    def fallback_router(self, prompt, exception):
        """Router xử lý khi gọi API chính thất bại hoặc bị ngắt mạch"""
        logger.info(f"Triggering fallback for '{prompt}' due to: {exception}")
        self.metrics.record_fallback_success()
        return f"Fallback response: Tạm thời không thể kết nối tới mô hình AI. Vui lòng thử lại sau."

    def process_request(self, prompt, chaos_mode=False):
        start_time = time.time()
        self.metrics.record_request()
        
        # 1. Kiểm tra Cache
        # Chú ý: Ở đây làm đơn giản là hash string prompt. Semantic cache thực tế sẽ dùng vector similarity (ví dụ qua sentence-transformers)
        if prompt in self.cache:
            logger.info("Cache Hit!")
            self.metrics.record_cache_hit()
            response = self.cache[prompt]
            
            latency = time.time() - start_time
            self.metrics.record_latency(latency)
            return response

        # 2. Gọi qua Circuit Breaker
        try:
            # Hàm gọi backend được bao bọc bởi circuit breaker
            @self.breaker
            def call_backend():
                return self.generate_response_backend(prompt, chaos_mode=chaos_mode)
            
            response = call_backend()
            
            # Lưu cache
            self.cache[prompt] = response
            
        except pybreaker.CircuitBreakerError as e:
            # Circuit breaker đang mở (Open State)
            self.metrics.record_failure()
            response = self.fallback_router(prompt, "Circuit Breaker is OPEN")
            
        except Exception as e:
            # Lỗi từ backend nhưng circuit breaker chưa mở
            self.metrics.record_failure()
            response = self.fallback_router(prompt, str(e))

        latency = time.time() - start_time
        self.metrics.record_latency(latency)
        return response
