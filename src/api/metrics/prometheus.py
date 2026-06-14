from prometheus_client import Counter, Gauge, Histogram

REQUEST_LATENCY = Histogram(
    "prediction_latency_seconds",
    "Model inference latency in seconds",
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)

REQUEST_COUNT = Counter(
    "predictions_total",
    "Total predictions served by label",
    labelnames=["label"],
)

MODEL_VERSION_INFO = Gauge(
    "model_version_info",
    "Model version currently loaded",
    labelnames=["version"],
)
