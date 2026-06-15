import time

from fastapi import APIRouter, Depends, HTTPException

from src.api.metrics.prometheus import (
    MODEL_VERSION_INFO,
    REQUEST_COUNT,
    REQUEST_LATENCY,
)
from src.api.middleware.auth import validate_api_key
from src.api.middleware.rate_limit import rate_limit
from src.api.models.ml_model import is_loaded, loaded_version, predict
from src.api.models.schemas import PredictRequest, PredictResponse

router = APIRouter()


@router.post(
    "/predict",
    response_model=PredictResponse,
    dependencies=[Depends(validate_api_key), Depends(rate_limit)]
)
def run_predict(request: PredictRequest) -> PredictResponse:
    if not is_loaded():
        raise HTTPException(status_code=503, detail="Model not loaded")
    start_time = time.time()
    results = predict(request.text)
    for r in results:
        r.label = r.label.upper()
    REQUEST_COUNT.labels(label=results[0].label).inc()
    REQUEST_LATENCY.observe(time.time() - start_time)
    MODEL_VERSION_INFO.labels(version=loaded_version() or "unknown").set(1)
    return PredictResponse(
        predictions=results, model_version=loaded_version() or "unknown"
    )
