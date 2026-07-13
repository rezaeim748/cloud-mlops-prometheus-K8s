"""HTTP load-test & Prometheus scrape verification script."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi.testclient import TestClient

from service.app import app

ROOT_DIR = Path(__file__).resolve().parent.parent


def run_load_test(n_requests: int = 300) -> dict:
    client = TestClient(app)
    latencies_ms: list[float] = []
    t_all = time.perf_counter()

    for i in range(n_requests):
        payload = {
            "temperature_c": 65.0 + (i % 40),
            "vibration_rms": 2.0 + (i % 5) * 0.8,
            "pressure_bar": 38.0 + (i % 10),
            "current_amp": 24.0 + (i % 12),
        }
        t0 = time.perf_counter()
        res = client.post("/predict", json=payload)
        assert res.status_code == 200
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    total_s = time.perf_counter() - t_all
    latencies_ms.sort()
    metrics_text = client.get("/metrics").text
    assert "ml_requests_total" in metrics_text
    assert "ml_inference_latency_seconds_bucket" in metrics_text

    report = {
        "requests": n_requests,
        "total_seconds": round(total_s, 3),
        "throughput_rps": round(n_requests / max(1e-6, total_s), 1),
        "p50_ms": round(latencies_ms[int(0.50 * n_requests)], 3),
        "p95_ms": round(latencies_ms[int(0.95 * n_requests)], 3),
        "p99_ms": round(latencies_ms[int(0.99 * n_requests)], 3),
        "prometheus_scrape_verified": True,
    }
    docs_dir = ROOT_DIR / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "load_test_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run_load_test(300), indent=2))
