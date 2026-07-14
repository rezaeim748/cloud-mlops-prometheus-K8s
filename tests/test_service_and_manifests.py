"""Automated pytest suite for FastAPI ML service, Prometheus metrics, drift alerts, and K8s/Helm/Grafana configs."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import yaml

from service.app import MetricsRegistry, app
import service.app as app_mod

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_health_probes_predict_and_prometheus_metrics() -> None:
    app_mod.registry = MetricsRegistry(drift_floor=0.72)
    client = TestClient(app)

    assert client.get("/health/live").json()["status"] == "alive"
    assert client.get("/health/ready").json()["status"] == "ready"

    res = client.post(
        "/predict",
        json={"temperature_c": 120.0, "vibration_rms": 8.5, "pressure_bar": 60.0, "current_amp": 45.0},
    )
    assert res.status_code == 200
    assert res.json()["predicted_class"] == "anomaly"

    m = client.get("/metrics")
    assert m.status_code == 200
    assert 'ml_requests_total{predicted_class="anomaly"} 1' in m.text
    assert "ml_inference_latency_seconds_count 1" in m.text


def test_confidence_drift_alert_triggers_on_ambiguous_inputs() -> None:
    app_mod.registry = MetricsRegistry(drift_floor=0.72)
    client = TestClient(app)

    # Boundary inputs near decision threshold (~0.5 confidence) should trigger drift gauge
    for _ in range(6):
        res = client.post(
            "/predict",
            json={"temperature_c": 75.0, "vibration_rms": 3.5, "pressure_bar": 40.0, "current_amp": 28.0},
        )
        assert res.status_code == 200

    assert "ml_drift_alert_active 1" in client.get("/metrics").text


def test_k8s_helm_prometheus_and_grafana_manifests_are_valid() -> None:
    docs = list(yaml.safe_load_all((ROOT_DIR / "k8s" / "manifests.yaml").read_text(encoding="utf-8")))
    kinds = {d["kind"] for d in docs}
    assert kinds == {"Deployment", "Service", "HorizontalPodAutoscaler"}

    chart = yaml.safe_load((ROOT_DIR / "helm" / "ml-service" / "Chart.yaml").read_text(encoding="utf-8"))
    assert chart["name"] == "ml-inference-service"

    prom = yaml.safe_load((ROOT_DIR / "observability" / "prometheus.yml").read_text(encoding="utf-8"))
    assert prom["scrape_configs"][0]["metrics_path"] == "/metrics"

    graf = json.loads((ROOT_DIR / "observability" / "grafana-dashboard.json").read_text(encoding="utf-8"))
    assert len(graf["panels"]) == 4
