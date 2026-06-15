import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from src.api.models.ml_model import load_model
from src.api.routes import api_keys, health, model_info, predict

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        load_model()
    except Exception:
        logger.exception("[STARTUP ERROR] load_model failed")
    yield


app = FastAPI(title="ModelShip", lifespan=lifespan)


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

app.include_router(health.router)
app.include_router(predict.router)
app.include_router(model_info.router)
app.include_router(api_keys.router)
