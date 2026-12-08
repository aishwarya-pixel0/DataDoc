from typing import Any, Dict, List, Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.class_imbalance_service import analyze_class_imbalance
from app.services.dataset_service import dataset_service
from app.services.ml_service import (
    CLASSIFICATION_MODELS,
    REGRESSION_MODELS,
    run_ml_experiment,
)

router = APIRouter(prefix="/ml", tags=["Class Imbalance & ML Playground"])


class ImbalancePayload(BaseModel):
    target_column: str


class MLTrainPayload(BaseModel):
    target_column: str
    feature_columns: List[str]
    task_type: str  # classification | regression
    model_name: str
    test_size: float = Field(default=0.2, ge=0.1, le=0.5)
    random_state: int = 42
    hyperparameters: Dict[str, Any] = Field(default_factory=dict)
    num_imputer: str = "median"
    cat_imputer: str = "most_frequent"
    scaler: str = "standard"  # standard | minmax | robust | none
    encoder: str = "onehot"   # onehot | ordinal
    resampling: str = "none"  # none | smote | random_oversample | random_undersample | class_weight
    compare_models: List[str] = Field(default_factory=list)


@router.get("/models")
def list_supported_models() -> dict:
    return {
        "classification": [
            {"id": k, "label": v} for k, v in CLASSIFICATION_MODELS.items()
        ],
        "regression": [
            {"id": k, "label": v} for k, v in REGRESSION_MODELS.items()
        ],
    }


@router.post("/{session_id}/class-imbalance")
def get_class_imbalance(session_id: str, payload: ImbalancePayload) -> dict:
    session = dataset_service.get_session(session_id)
    return analyze_class_imbalance(session.working_df, target_column=payload.target_column)


@router.post("/{session_id}/train")
def train_and_evaluate(session_id: str, payload: MLTrainPayload) -> dict:
    session = dataset_service.get_session(session_id)
    result = run_ml_experiment(
        df=session.working_df,
        filename=session.filename,
        file_type=session.file_type,
        target_column=payload.target_column,
        feature_columns=payload.feature_columns,
        task_type=payload.task_type,
        model_name=payload.model_name,
        test_size=payload.test_size,
        random_state=payload.random_state,
        hyperparameters=payload.hyperparameters,
        num_imputer=payload.num_imputer,
        cat_imputer=payload.cat_imputer,
        scaler=payload.scaler,
        encoder=payload.encoder,
        resampling=payload.resampling,
        compare_models=payload.compare_models,
    )
    session.ml_experiments.append(result)
    if len(session.ml_experiments) > 10:
        session.ml_experiments = session.ml_experiments[-10:]
    return result


@router.get("/{session_id}/experiments")
def list_experiments(session_id: str) -> dict:
    session = dataset_service.get_session(session_id)
    return {"experiments": session.ml_experiments}
