import os
import tempfile

import mlflow
import mlflow.transformers
from transformers import pipeline

ARTIFACT_ROOT = "/mlflow/artifacts"

def register_model(model_name: str, model_path: str, tracking_uri: str) -> None:
    mlflow.set_tracking_uri(tracking_uri)
    client = mlflow.tracking.MlflowClient()

    experiment = client.get_experiment_by_name("Default")
    if experiment is None:
        mlflow.create_experiment("Default", artifact_location=ARTIFACT_ROOT)
    mlflow.set_experiment("Default")
    pipe = pipeline("sentiment-analysis", model=model_path)
    with tempfile.TemporaryDirectory() as tmpdir:
        mlflow.transformers.save_model(
            pipe, tmpdir,
            pip_requirements=["transformers", "torch"],
        )
        
        with mlflow.start_run():
            mlflow.log_artifacts(tmpdir, artifact_path=model_name)
            model_uri = f"runs:/{mlflow.active_run().info.run_id}/{model_name}"
            res = mlflow.register_model(model_uri, model_name)
            client.set_registered_model_alias(
                name=model_name,
                alias="Production",
                version=res.version
            )
            print(f"Model '{model_name}' registered from '{model_path}'.")


if __name__ == "__main__":
    import sys
    MODEL_NAME = sys.argv[1] if len(sys.argv) > 1 else "sentiment-classifier"
    MODEL_PATH = (
        sys.argv[2] if len(sys.argv) > 2 else "philschmid/tiny-bert-sst2-distilled"
    )
    MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5001")

    register_model(MODEL_NAME, MODEL_PATH, MLFLOW_TRACKING_URI)