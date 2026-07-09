"""Production FastAPI ML inference service with K8s probes, drift monitoring & Prometheus /metrics."""

from __future__ import annotations

from collections import deque
import math
import time
from typing import Any

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

app = FastAPI(
    title="Cloud-Native ML Inference Service (K8s + Prometheus)",
    version="1.0.0",
)

# In-memory Prometheus metrics state
LATENCY_BUCKETS = (0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25)


class MetricsRegistry:
    def __init__(self, drift_floor: float = 0.72) -> None:
        self.drift_floor = drift_floor
        self.requests_total: dict[str, int] = {"ok": 0, "anomaly": 0}
        self.bucket_counts: dict[float, int] = {b: 0 for b in LATENCY_BUCKETS}
        self.latency_sum = 0.0
        self.latency_count = 0
        self.recent_confidences: deque[float] = deque(maxlen=50)

    def observe(self, label: str, confidence: float, latency_s: float) -> None:
        self.requests_total[label] = self.requests_total.get(label, 0) + 1
        self.latency_sum += latency_s
        self.latency_count += 1
        for b in LATENCY_BUCKETS:
            if latency_s <= b:
                self.bucket_counts[b] += 1
        self.recent_confidences.append(confidence)

    @property
    def avg_confidence(self) -> float:
        if not self.recent_confidences:
            return 1.0
        return sum(self.recent_confidences) / len(self.recent_confidences)

    @property
    def drift_alert(self) -> int:
        return 1 if (len(self.recent_confidences) >= 5 and self.avg_confidence < self.drift_floor) else 0

    def render_prometheus(self) -> str:
        lines = [
            "# HELP ml_requests_total Total ML inference requests by predicted class.",
            "# TYPE ml_requests_total counter",
            f'ml_requests_total{{predicted_class="ok"}} {self.requests_total.get("ok", 0)}',
            f'ml_requests_total{{predicted_class="anomaly"}} {self.requests_total.get("anomaly", 0)}',
            "# HELP ml_inference_latency_seconds ML inference latency histogram in seconds.",
            "# TYPE ml_inference_latency_seconds histogram",
        ]
        for b in LATENCY_BUCKETS:
            lines.append(f'ml_inference_latency_seconds_bucket{{le="{b}"}} {self.bucket_counts[b]}')
        lines.append(f'ml_inference_latency_seconds_bucket{{le="+Inf"}} {self.latency_count}')
        lines.append(f"ml_inference_latency_seconds_sum {self.latency_sum:.6f}")
        lines.append(f"ml_inference_latency_seconds_count {self.latency_count}")
        lines.extend(
            [
                "# HELP ml_prediction_confidence_avg Rolling average prediction confidence.",
                "# TYPE ml_prediction_confidence_avg gauge",
                f"ml_prediction_confidence_avg {self.avg_confidence:.4f}",
                "# HELP ml_drift_alert_active Binary gauge (1 = rolling confidence below drift floor).",
                "# TYPE ml_drift_alert_active gauge",
                f"ml_drift_alert_active {self.drift_alert}",
            ]
        )
        return "\n".join(lines) + "\n"


registry = MetricsRegistry()


class PredictRequest(BaseModel):
    temperature_c: float = Field(ge=-50.0, le=600.0)
    vibration_rms: float = Field(ge=0.0, le=100.0)
    pressure_bar: float = Field(ge=0.0, le=500.0)
    current_amp: float = Field(ge=0.0, le=500.0)


@app.get("/health/live")
def liveness() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/health/ready")
def readiness() -> dict[str, str]:
    return {"status": "ready", "model_version": "risk-scorer-v1"}


@app.post("/predict")
def predict(req: PredictRequest) -> dict[str, Any]:
    t0 = time.perf_counter()
    # Compact calibrated logistic risk scorer (deterministic, sub-millisecond)
    z = (
        0.045 * (req.temperature_c - 75.0)
        + 0.42 * (req.vibration_rms - 3.5)
        + 0.03 * (req.pressure_bar - 40.0)
        + 0.025 * (req.current_amp - 28.0)
    )
    prob_anomaly = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
    label = "anomaly" if prob_anomaly >= 0.5 else "ok"
    confidence = prob_anomaly if label == "anomaly" else (1.0 - prob_anomaly)
    lat_s = time.perf_counter() - t0

    registry.observe(label=label, confidence=confidence, latency_s=lat_s)
    return {
        "predicted_class": label,
        "anomaly_probability": round(prob_anomaly, 4),
        "confidence": round(confidence, 4),
        "latency_ms": round(lat_s * 1000.0, 3),
        "drift_alert": bool(registry.drift_alert),
    }


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> PlainTextResponse:
    return PlainTextResponse(
        content=registry.render_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
