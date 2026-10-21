<div align="center">

# ModelShip

**A mini-SageMaker built from scratch — ship a trained model to production through a secure, observable, self-hosted MLOps pipeline.**

[![CI](https://github.com/a-korath/modelship/actions/workflows/ci.yml/badge.svg)](https://github.com/a-korath/modelship/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-async-009688)
![Kubernetes](https://img.shields.io/badge/Kubernetes-GKE-326ce5)
![MLflow](https://img.shields.io/badge/MLflow-registry-0194e2)

[What it does](#what-it-does) • [Architecture](#architecture) • [Design decisions](#design-decisions) • [API](#api) • [Getting started](#getting-started)

<img src="docs/demo.gif" alt="Live HTTPS inference against the deployed API" width="760">

</div>

ModelShip takes an off-the-shelf model and does everything a real platform team does *around* it: a versioned model registry, an authenticated inference API, TLS, autoscaling, metrics, and alerts — running on managed Kubernetes, reproducible from manifests. The model is intentionally boring (a HuggingFace DistilBERT sentiment classifier); every joule of effort goes into the infrastructure.

> [!NOTE]
> The live endpoint is an **ephemeral demo** — the GKE cluster is spun up to prove the deploy, then torn down to stay at zero standing cost. The deployment is fully reproducible from the manifests in [`k8s/`](k8s/).

## What it does

- **Authenticated inference API** — FastAPI with Bearer API keys, role-based admin endpoints, token-bucket rate limiting, and strict Pydantic input validation.
- **Model registry** — self-hosted MLflow tracking server; models are versioned, registered, and loaded by name at startup. The model artifact lives in object storage (GCS), not baked into the image.
- **Production Kubernetes** — runs on GKE behind an nginx ingress with automatic TLS (Let's Encrypt via cert-manager), a horizontal pod autoscaler, and a config/secret split.
- **Observability** — Prometheus scrapes request/latency metrics off `/metrics`; Grafana dashboards for API performance and model health; alert rules for latency, uptime, and traffic SLOs.
- **CI** — GitHub Actions runs ruff + pytest on every push and builds and pushes the image to GCP Artifact Registry via Workload Identity Federation (OIDC, no long-lived keys).

## Architecture

```mermaid
flowchart TD
    Client([Client]) -->|HTTPS| DNS[Cloudflare DNS<br/>modelship.arjunkorath.com]
    DNS --> LB[GKE LoadBalancer]
    LB --> Ingress[nginx ingress<br/>+ cert-manager TLS]
    Ingress --> API

    subgraph API[FastAPI pod no cloud credentials]
        Auth[Bearer auth · rate limit · validation] --> Predict[/predict · /model/info · /healthz/]
        Predict --> Metrics[/metrics/]
    end

    API -->|load model by name| MLflow[MLflow registry]
    MLflow -->|artifact proxy| GCS[(GCS bucket)]
    Prom[Prometheus] -.scrape.-> Metrics
    Grafana[Grafana] -.query.-> Prom
```

The request path: Cloudflare A record → GKE L4 load balancer → nginx ingress (terminates TLS with a Let's Encrypt cert issued automatically by cert-manager) → FastAPI. The API resolves the model **by name** from the MLflow registry, which proxies the artifact out of GCS — so the API pod itself holds no cloud credentials.

## Design decisions

The interesting engineering is in the trade-offs, not the `kubectl apply`.

> [!IMPORTANT]
> **The API pod runs with *no* GCS credentials.** It never talks to object storage directly — it asks the MLflow server for the model, and MLflow proxies the artifact. A compromised inference pod can't enumerate or exfiltrate the bucket. The credential boundary lives on one service, not on every replica.

> [!IMPORTANT]
> **TLS is HTTP-01, which constrains DNS.** cert-manager proves domain ownership by serving a token over plain `:80`, so Let's Encrypt must reach the ingress directly. That forces the Cloudflare record to **grey-cloud (DNS-only)** during issuance — orange-cloud (proxied) would have Cloudflare terminate TLS and intercept the challenge. You can flip to proxied *after* the cert issues.

> [!IMPORTANT]
> **Resource requests are a scheduling contract, not a hint.** An early deploy stalled at `0/1` for 84 minutes. Root cause wasn't the manifests — a too-low memory *request* (`100Mi` for a process that loads a ~270MB BERT model) let the scheduler bin-pack the API pod onto an already-full node. The node went memory-overcommitted, the kubelet became unresponsive, and the app never bound its port. Fix: honest request (`512Mi`) + one more node. The lesson is that requests drive bin-packing, and under-requesting a heavy pod corrupts the whole node.

> [!NOTE]
> **Demonstrate-once posture.** Cloud infra is treated as ephemeral: spin up, prove it end-to-end, record it, tear down. The repo is the source of truth; there is no standing cluster to pay for or patch.

## API

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/predict` | Bearer | Run inference. Body: `{"text": "..."}` (1–512 chars). |
| `GET` | `/model/info` | — | Loaded model name, version, and load time. |
| `GET` | `/healthz` | — | Liveness. |
| `GET` | `/readyz` | — | Readiness — gates on the model being loaded. |
| `GET` | `/metrics` | — | Prometheus exposition. |
| `POST` | `/generate_key` | Admin | Mint an API key for a role. |
| `GET` | `/list_keys` | Admin | List active keys. |
| `DELETE` | `/deactivate_key` | Admin | Revoke a key. |
| `GET` | `/docs` | — | Auto-generated OpenAPI UI. |

```bash
curl https://modelship.arjunkorath.com/model/info
# {"model_name":"sentiment-classifier","model_version":"1","model_loaded":true,...}

curl -X POST https://modelship.arjunkorath.com/predict \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"text": "shipping this felt great"}'
# {"predictions":[{"label":"POSITIVE","score":0.99}],"model_version":"1"}
```

## Tech stack

| Layer | Choice |
|---|---|
| Serving | FastAPI + Uvicorn, Pydantic v2 validation |
| Registry | MLflow (self-hosted tracking server, GCS artifact store) |
| Model | HuggingFace DistilBERT sentiment classifier |
| Orchestration | GKE — nginx ingress, cert-manager, HPA |
| TLS / DNS | Let's Encrypt (HTTP-01) · Cloudflare |
| Observability | Prometheus + Grafana |
| Auth | Custom middleware — Bearer API keys, RBAC, token-bucket rate limiting |
| CI | GitHub Actions — ruff + pytest, Artifact Registry push via Workload Identity Federation |
| Tooling | Docker (multi-stage), Makefile, Ruff, Pytest |

## Getting started

<details>
<summary><strong>Run locally with Docker Compose</strong></summary>

```bash
make build        # build the API image
docker compose up # API + MLflow + Prometheus + Grafana
```

API on `:8000` (`/docs` for the OpenAPI UI), MLflow on `:5001`, Grafana on `:3000`.
</details>

<details>
<summary><strong>Deploy to Kubernetes</strong></summary>

```bash
kubectl apply -f k8s/cluster-issuer.yaml   # Let's Encrypt ClusterIssuer
kubectl apply -f k8s/mlflow.yaml           # registry (GCS-backed)
kubectl apply -f k8s/configmap.yaml \
              -f k8s/deployment.yaml \
              -f k8s/service.yaml \
              -f k8s/hpa.yaml
kubectl apply -f k8s/ingress.yaml          # ingress + TLS
```

Point a **grey-cloud** DNS A record at the ingress LoadBalancer IP; cert-manager issues the cert automatically once the name resolves.
</details>

<details>
<summary><strong>Develop</strong></summary>

```bash
pip install -e ".[dev]"   # API + ML + test + lint extras
make lint                 # ruff
make test                 # pytest (integration tests skipped without live MLflow)
```
</details>

## Repository layout

```
src/api/          FastAPI app — routes, auth/rate-limit middleware, model loader, Prometheus metrics
k8s/              GKE manifests — deployment, service, ingress, HPA, cluster-issuer, MLflow
monitoring/       Prometheus config, alert rules, Grafana dashboards & provisioning
docker/           Multi-stage Dockerfiles (API, MLflow, dev)
tests/            Pytest suite (unit + integration markers)
```
