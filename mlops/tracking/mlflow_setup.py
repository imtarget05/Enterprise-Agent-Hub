import os
from typing import Optional

import mlflow
from mlflow.tracking import MlflowClient
from mlflow.exceptions import MlflowException

DEFAULT_EXPERIMENT_NAME = "enterprise-agent-hub"
DEFAULT_TRACKING_URI = None
DEFAULT_REGISTRY_URI = None


def setup_mlflow(
    experiment_name: str = DEFAULT_EXPERIMENT_NAME,
    tracking_uri: Optional[str] = DEFAULT_TRACKING_URI,
    registry_uri: Optional[str] = DEFAULT_REGISTRY_URI,
    set_experiment: bool = True,
) -> MlflowClient:
    if tracking_uri:
        mlflow.set_tracking_uri(tracking_uri)
        if registry_uri:
            mlflow.set_registry_uri(registry_uri)
    else:
        mlflow_dir = os.path.abspath("mlruns")
        os.makedirs(mlflow_dir, exist_ok=True)
        mlflow.set_tracking_uri(f"file:{mlflow_dir}")

    if set_experiment:
        try:
            experiment = mlflow.get_experiment_by_name(experiment_name)
            if experiment is None:
                experiment_id = mlflow.create_experiment(
                    name=experiment_name,
                    artifact_location=os.path.abspath(f"mlruns/{experiment_name}"),
                )
                print(f"Created experiment '{experiment_name}' (id={experiment_id})")
            else:
                experiment_id = experiment.experiment_id
                print(f"Using experiment '{experiment_name}' (id={experiment_id})")
            mlflow.set_experiment(experiment_name)
        except MlflowException as e:
            print(f"MLflow experiment setup warning: {e}")
            mlflow.set_experiment(experiment_name)

    client = MlflowClient()
    return client


def log_model_to_registry(
    model,
    artifact_path: str = "model",
    model_name: str = "enterprise-agent-hub-qwen",
    stage: str = "Staging",
    registered_model_version: Optional[int] = None,
    model_config: Optional[dict] = None,
):
    try:
        mlflow.transformers.log_model(
            transformers_model=model,
            artifact_path=artifact_path,
            registered_model_name=model_name,
            model_config=model_config or {},
        )
        print(f"Model logged to MLflow registry as '{model_name}'")

        client = MlflowClient()
        latest_version = client.get_latest_versions(model_name, stages=["None"])
        if latest_version:
            version = latest_version[-1].version
            client.transition_model_version_stage(
                name=model_name,
                version=version,
                stage=stage,
            )
            print(f"Model version {version} transitioned to '{stage}'")
    except Exception as e:
        print(f"MLflow model registry logging skipped (non-fatal): {e}")


def get_registry_client() -> MlflowClient:
    return MlflowClient()


def list_experiments() -> list:
    client = MlflowClient()
    return client.search_experiments()


def get_run(run_id: str):
    client = MlflowClient()
    return client.get_run(run_id)


if __name__ == "__main__":
    client = setup_mlflow()
    experiments = list_experiments()
    print(f"MLflow tracking URI: {mlflow.get_tracking_uri()}")
    print(f"MLflow registry URI: {mlflow.get_registry_uri()}")
    print(f"Experiments: {[e.name for e in experiments]}")
