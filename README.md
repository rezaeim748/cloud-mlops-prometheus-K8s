# Cloud-Native ML Observability & Kubernetes Deployment Stack

Production-oriented deployment and observability reference stack wrapping a FastAPI ML risk-scoring service with **Prometheus `/metrics`** exposition, **Kubernetes manifests** (Deployment, Service, HPA, liveness/readiness probes, non-root security context), a **Helm chart**, a **Terraform IaC** module, **Grafana dashboard JSON**, and an automated load-test benchmark.

---

## Architecture

- **FastAPI ML Service (`service/app.py`, port 8005):** `/predict`, `/health/live`, `/health/ready`, and Prometheus text-format `/metrics` (`ml_requests_total`, `ml_inference_latency_seconds_bucket`, `ml_prediction_confidence_avg`, `ml_drift_alert_active`).
- **Kubernetes & Helm (`k8s/manifests.yaml`, `helm/ml-service/`):** 2–6 replica HorizontalPodAutoscaler (70% CPU target), resource requests/limits, non-root UID `10001`, Prometheus scrape annotations.
- **Terraform IaC (`terraform/main.tf`):** Provisions the `mlops` Kubernetes namespace and deploys the Helm chart declaratively.
- **Prometheus & Grafana (`observability/`):** Preconfigured `prometheus.yml` scrape config and 4-panel `grafana-dashboard.json` (RPS, p95 latency, rolling confidence, drift alert gauge).

---

## Measured Load-Test Benchmark (`python -m scripts.load_test`, 300 Requests via ASGI)

| Metric | Measured Result |
|---|---:|
| **Requests Executed** | 300 |
| **Throughput** | **110.4 RPS** |
| **p50 Latency** | **8.09 ms** |
| **p95 Latency** | **11.68 ms** |
| **p99 Latency** | **28.58 ms** |
| **Prometheus `/metrics` Scrape Verified** | **Yes** |

---

## Honest Scope & Quick Start

- **Scope:** Service endpoints, Prometheus exposition, confidence-drift alerting, load-test latencies, and YAML/JSON manifest schemas are verified automatically via `pytest` and GitHub Actions CI. Kubernetes/Terraform deployment templates are infrastructure-as-code definitions rather than a live hosted cloud cluster.

```bash
pip install -r requirements.txt
pytest -v
python -m scripts.load_test
docker compose up --build   # Runs FastAPI (:8005) + Prometheus (:9090)
```
