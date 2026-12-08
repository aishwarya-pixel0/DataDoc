from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.services.dataset_service import dataset_service
from app.services.duplicate_service import analyze_duplicates, apply_duplicate_treatment
from app.services.missing_value_service import analyze_missing_values, apply_missing_treatment
from app.services.outlier_service import apply_outlier_treatment, detect_outliers
from app.services.quality_service import evaluate_data_quality

router = APIRouter(prefix="/quality", tags=["Data Quality, Missing Values, Duplicates & Outliers"])


class ValidationRule(BaseModel):
    id: Optional[str] = None
    rule_type: str  # numeric_range | required_column | allowed_categories | unique_identifier
    column: str
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    allowed_values: Optional[List[str]] = None


class ValidationRulesPayload(BaseModel):
    rules: List[ValidationRule]


class QualityEvaluatePayload(BaseModel):
    weights: Optional[Dict[str, float]] = None


class MissingTreatmentPayload(BaseModel):
    strategy: str
    columns: List[str] = Field(default_factory=list)
    constant_value: Optional[Any] = None
    n_neighbors: int = Field(default=5, ge=1, le=50)
    interpolation_method: str = "linear"
    preview_only: bool = True


class DuplicateTreatmentPayload(BaseModel):
    action: str  # keep_first | keep_last | remove_all_duplicates | remove_selected
    subset_columns: List[str] = Field(default_factory=list)
    row_indices: List[int] = Field(default_factory=list)
    preview_only: bool = True


class OutlierDetectPayload(BaseModel):
    column: Optional[str] = None
    iqr_multiplier: float = Field(default=1.5, ge=0.5, le=5.0)
    zscore_threshold: float = Field(default=3.0, ge=1.0, le=6.0)
    contamination: float = Field(default=0.05, ge=0.005, le=0.45)
    n_estimators: int = Field(default=100, ge=10, le=500)
    random_state: int = 42
    scatter_x_column: Optional[str] = None


class OutlierTreatmentPayload(BaseModel):
    column: str
    action: str  # remove | cap | transform
    row_indices: List[int] = Field(default_factory=list)
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None
    transform_method: str = "log1p"
    preview_only: bool = True


@router.get("/{session_id}")
def get_quality_assessment(session_id: str) -> dict:
    session = dataset_service.get_session(session_id)
    return evaluate_data_quality(session.working_df, validation_rules=session.validation_rules)


@router.post("/{session_id}/evaluate")
def evaluate_quality_with_weights(session_id: str, payload: QualityEvaluatePayload) -> dict:
    session = dataset_service.get_session(session_id)
    return evaluate_data_quality(
        session.working_df,
        validation_rules=session.validation_rules,
        weights=payload.weights,
    )


@router.post("/{session_id}/rules")
def save_validation_rules(session_id: str, payload: ValidationRulesPayload) -> dict:
    session = dataset_service.get_session(session_id)
    session.validation_rules = [r.model_dump() for r in payload.rules]
    return evaluate_data_quality(session.working_df, validation_rules=session.validation_rules)


@router.get("/{session_id}/missing")
def get_missing_analysis(
    session_id: str,
    has_temporal_order: bool = Query(default=False),
) -> dict:
    session = dataset_service.get_session(session_id)
    return analyze_missing_values(session.working_df, has_temporal_order=has_temporal_order)


@router.post("/{session_id}/missing/apply")
def treat_missing_values(session_id: str, payload: MissingTreatmentPayload) -> dict:
    session = dataset_service.get_session(session_id)
    new_df, comparison, code = apply_missing_treatment(
        df=session.working_df,
        strategy=payload.strategy,
        columns=payload.columns,
        constant_value=payload.constant_value,
        n_neighbors=payload.n_neighbors,
        interpolation_method=payload.interpolation_method,
    )
    if not payload.preview_only:
        entry = session.history.record_operation(
            df_before=session.working_df,
            df_after=new_df,
            operation_type=f"missing_{payload.strategy}",
            description=f"Missing value treatment ({payload.strategy}) on {', '.join(payload.columns) or 'all columns'}",
            affected_columns=payload.columns,
            parameters={
                "strategy": payload.strategy,
                "constant_value": payload.constant_value,
                "n_neighbors": payload.n_neighbors,
            },
            affected_records=comparison["affected_records"],
            python_code=code,
        )
        session.working_df = new_df
        return {
            "applied": True,
            "comparison": comparison,
            "python_code": code,
            "operation_id": entry.operation_id,
            "session": session.to_info().model_dump(mode="json"),
        }
    return {"applied": False, "comparison": comparison, "python_code": code}


@router.get("/{session_id}/duplicates")
def get_duplicates_analysis(
    session_id: str,
    subset_columns: Optional[str] = Query(default=None, description="Comma-separated column names"),
) -> dict:
    session = dataset_service.get_session(session_id)
    cols = [c.strip() for c in subset_columns.split(",") if c.strip()] if subset_columns else None
    return analyze_duplicates(session.working_df, subset_columns=cols)


@router.post("/{session_id}/duplicates/apply")
def treat_duplicates(session_id: str, payload: DuplicateTreatmentPayload) -> dict:
    session = dataset_service.get_session(session_id)
    new_df, impact, code = apply_duplicate_treatment(
        df=session.working_df,
        action=payload.action,
        subset_columns=payload.subset_columns,
        row_indices=payload.row_indices,
    )
    if not payload.preview_only:
        entry = session.history.record_operation(
            df_before=session.working_df,
            df_after=new_df,
            operation_type=f"duplicates_{payload.action}",
            description=f"Duplicate treatment ({payload.action}) removing {impact['rows_removed']} row(s)",
            affected_columns=payload.subset_columns,
            parameters={"action": payload.action, "subset_columns": payload.subset_columns},
            affected_records=impact["rows_removed"],
            python_code=code,
        )
        session.working_df = new_df
        return {
            "applied": True,
            "impact": impact,
            "python_code": code,
            "operation_id": entry.operation_id,
            "session": session.to_info().model_dump(mode="json"),
        }
    return {"applied": False, "impact": impact, "python_code": code}


@router.post("/{session_id}/outliers/detect")
def run_outlier_detection(session_id: str, payload: OutlierDetectPayload) -> dict:
    session = dataset_service.get_session(session_id)
    return detect_outliers(
        df=session.working_df,
        column=payload.column,
        iqr_multiplier=payload.iqr_multiplier,
        zscore_threshold=payload.zscore_threshold,
        contamination=payload.contamination,
        n_estimators=payload.n_estimators,
        random_state=payload.random_state,
        scatter_x_column=payload.scatter_x_column,
    )


@router.post("/{session_id}/outliers/apply")
def treat_outliers(session_id: str, payload: OutlierTreatmentPayload) -> dict:
    session = dataset_service.get_session(session_id)
    new_df, impact, code = apply_outlier_treatment(
        df=session.working_df,
        column=payload.column,
        action=payload.action,
        row_indices=payload.row_indices,
        lower_bound=payload.lower_bound,
        upper_bound=payload.upper_bound,
        transform_method=payload.transform_method,
    )
    if not payload.preview_only:
        entry = session.history.record_operation(
            df_before=session.working_df,
            df_after=new_df,
            operation_type=f"outlier_{payload.action}",
            description=f"Outlier treatment ({payload.action}) on '{payload.column}'",
            affected_columns=[payload.column],
            parameters={
                "action": payload.action,
                "lower_bound": payload.lower_bound,
                "upper_bound": payload.upper_bound,
                "transform_method": payload.transform_method,
            },
            affected_records=impact["affected_records"],
            python_code=code,
        )
        session.working_df = new_df
        return {
            "applied": True,
            "impact": impact,
            "python_code": code,
            "operation_id": entry.operation_id,
            "session": session.to_info().model_dump(mode="json"),
        }
    return {"applied": False, "impact": impact, "python_code": code}
