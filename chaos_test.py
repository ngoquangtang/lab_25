import time
import json
import csv
from gateway import ReliabilityGateway

def run_chaos_test():
    print("=== Khởi động Chaos Test cho Reliability Gateway ===")
    gateway = ReliabilityGateway()
    
    prompts = [
        "What is the capital of France?",
        "Explain quantum computing",
        "Write a python script for sorting",
        "What is the capital of France?", # Sẽ trúng cache
        "Explain quantum computing",      # Sẽ trúng cache
    ]
    
    # 1. Baseline - Không có lỗi
    print("\n--- Phase 1: Baseline (No Chaos) ---")
    for p in prompts[:3]:
        res = gateway.process_request(p, chaos_mode=False)
        print(f"Req: '{p}' -> {res[:40]}...")
        
    # 2. Cache Testing
    print("\n--- Phase 2: Cache Testing ---")
    for p in prompts[3:]:
        res = gateway.process_request(p, chaos_mode=False)
        print(f"Req: '{p}' -> {res[:40]}...")

    # 3. Chaos Mode - Kích hoạt Circuit Breaker
    print("\n--- Phase 3: Chaos Mode (Errors & Circuit Breaker) ---")
    for i in range(7):
        p = f"Chaos prompt {i}"
        res = gateway.process_request(p, chaos_mode=True)
        print(f"Req {i}: -> {res}")
        time.sleep(0.5)
        
    # 4. Recovery - Đợi Circuit Breaker phục hồi (Half-Open -> Closed)
    print("\n--- Phase 4: Recovery (Wait for CB to reset) ---")
    print("Waiting 6 seconds...")
    time.sleep(6)
    
    for i in range(2):
        p = f"Recovery prompt {i}"
        res = gateway.process_request(p, chaos_mode=False)
        print(f"Req {i}: -> {res[:40]}...")

    # Xuất Metrics
    metrics = gateway.metrics.get_metrics()
    
    # Ghi ra file JSON
    with open('metrics.json', 'w', encoding='utf-8') as f:
        json.dump(metrics, f, indent=4)
        
    # Ghi ra file CSV
    with open('metrics.csv', 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=metrics.keys())
        writer.writeheader()
        writer.writerow(metrics)
        
    print("\n=== Chaos Test Hoàn Tất ===")
    print("Metrics:")
    print(json.dumps(metrics, indent=4))
    print("Đã lưu kết quả vào metrics.json và metrics.csv")

if __name__ == "__main__":
    run_chaos_test()
