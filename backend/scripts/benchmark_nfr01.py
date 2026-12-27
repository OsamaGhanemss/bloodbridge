"""Lightweight NFR-01 / T-19 benchmark (no extra dependencies required).

Simulates 100 concurrent requests against /api/dashboard/stock and /api/requests
and reports p50, p95, and p99 latency against the < 2.0 s requirement.
"""

import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
CONCURRENCY = int(sys.argv[2]) if len(sys.argv) > 2 else 100
TOTAL_REQUESTS = int(sys.argv[3]) if len(sys.argv) > 3 else 200


def get_token() -> str:
    req = urllib.request.Request(
        f"{BASE_URL}/api/auth/mock-token",
        data=json.dumps({"role": "bank_officer"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))["access_token"]


def hit(url: str, token: str) -> tuple[int, float]:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
            return resp.status, (time.perf_counter() - start) * 1000.0
    except Exception:
        return 0, (time.perf_counter() - start) * 1000.0


def percentile(sorted_vals: list[float], pct: float) -> float:
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def main() -> None:
    token = get_token()
    urls = [
        f"{BASE_URL}/api/dashboard/stock",
        f"{BASE_URL}/api/requests?state=Open",
    ]
    latencies: list[float] = []
    errors = 0

    with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
        futures = [
            pool.submit(hit, urls[i % len(urls)], token)
            for i in range(TOTAL_REQUESTS)
        ]
        for fut in as_completed(futures):
            code, ms = fut.result()
            if code != 200:
                errors += 1
            latencies.append(ms)

    latencies.sort()
    p50 = percentile(latencies, 50)
    p95 = percentile(latencies, 95)
    p99 = percentile(latencies, 99)
    print(
        f"Benchmark complete: requests={TOTAL_REQUESTS} concurrency={CONCURRENCY} "
        f"errors={errors} p50={p50:.1f}ms p95={p95:.1f}ms p99={p99:.1f}ms"
    )
    print("NFR-01 (<2000ms p95):", "PASS" if (errors == 0 and p95 < 2000) else "CHECK")


if __name__ == "__main__":
    main()
