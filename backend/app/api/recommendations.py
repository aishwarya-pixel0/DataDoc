from typing import Any, Dict, Optional
from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.core.exceptions import InvalidOperationError
from app.services.dataset_service import dataset_service
from app.services.duplicate_service import apply_duplicate_treatment
from app.services.missing_value_service import apply_missing_treatment
from app.services.preprocessing_service import execute_transformation
from app.services.recommendation_engine import generate_recommendations

router = APIRouter(prefix="/recommendations", tags=["Intelligent Recommendations"])


class RecommendationActionPayload(BaseModel):
    recommendation_id: str
    target_column: Optional[str] = None


@router.get("/{session_id}")
def get_recommendations(
    session_id: str,
    target_column: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    skew_threshold: Optional[float] = Query(default=None),
    correlation_threshold: Optional[float] = Query(default=None),
) -> dict:
    session = dataset_service.get_session(session_id)
    thresholds: Dict[str, float] = {}
    if skew_threshold is not None:
        thresholds["skew_threshold"] = skew_threshold
    if correlation_threshold is not None:
        thresholds["correlation_threshold"] = correlation_threshold

    result = generate_recommendations(
        df=session.working_df,
        target_column=target_column,
        thresholds=thresholds or None,
        dismissed_ids=session.dismissed_recommendations,
        applied_ids=session.applied_recommendations,
    )
    recs = result["recommendations"]
    if category and category != "all":
        recs = [r for r in recs if r["category"] == category]
    if severity and severity != "all":
        recs = [r for r in recs if r["severity"] == severity]
    if status and status != "all":
        recs = [r for r in recs if r["status"] == status]

    result["filtered_recommendations"] = recs
    return result


@router.post("/{session_id}/dismiss")
def dismiss_recommendation(session_id: str, payload: RecommendationActionPayload) -> dict:
    session = dataset_service.get_session(session_id)
    session.dismissed_recommendations.add(payload.recommendation_id)
    return {"dismissed": True, "recommendation_id": payload.recommendation_id}


@router.post("/{session_id}/revisit")
def revisit_recommendation(session_id: str, payload: RecommendationActionPayload) -> dict:
    session = dataset_service.get_session(session_id)
    session.dismissed_recommendations.discard(payload.recommendation_id)
    return {"revisited": True, "recommendation_id": payload.recommendation_id}


@router.post("/{session_id}/apply")
def apply_recommendation(session_id: str, payload: RecommendationActionPayload) -> dict:
    session = dataset_service.get_session(session_id)
    rec_bundle = generate_recommendations(
        df=session.working_df,
        target_column=payload.target_column,
        dismissed_ids=session.dismissed_recommendations,
        applied_ids=session.applied_recommendations,
    )
    match = next(
        (r for r in rec_bundle["recommendations"] if r["id"] == payload.recommendation_id),
        None,
    )
    if not match or not match.get("action_spec"):
        raise InvalidOperationError(
            f"Recommendation '{payload.recommendation_id}' cannot be auto-applied or is no longer active."
        )

    spec: Dict[str, Any] = match["action_spec"]
    module = spec.get("module")

    if module == "missing":
        new_df, comparison, code = apply_missing_treatment(
            df=session.working_df,
            strategy=spec["strategy"],
            columns=spec["columns"],
        )
        affected_records = comparison["affected_records"]
        op_type = f"missing_{spec['strategy']}"
        cols = spec["columns"]
    elif module == "duplicates":
        new_df, impact, code = apply_duplicate_treatment(
            df=session.working_df,
            action=spec["action"],
        )
        affected_records = impact["rows_removed"]
        op_type = f"duplicates_{spec['action']}"
        cols = []
    elif module == "preprocessing":
        new_df, preview, code = execute_transformation(
            df=session.working_df,
            operation=spec["operation"],
            columns=spec.get("columns", []),
            params=spec.get("params", {}),
        )
        affected_records = preview["affected_records"]
        op_type = spec["operation"]
        cols = spec.get("columns", [])
    else:
        raise InvalidOperationError(
            "This recommendation guides modeling in ML Playground / Class Imbalance rather than mutating the working dataset."
        )

    entry = session.history.record_operation(
        df_before=session.working_df,
        df_after=new_df,
        operation_type=op_type,
        description=f"Applied recommendation: {match['recommended_action']}",
        affected_columns=cols,
        parameters=spec,
        affected_records=affected_records,
        python_code=code,
    )
    session.working_df = new_df
    session.applied_recommendations.add(payload.recommendation_id)
    session.dismissed_recommendations.discard(payload.recommendation_id)

    return {
        "applied": True,
        "recommendation_id": payload.recommendation_id,
        "operation_id": entry.operation_id,
        "python_code": code,
        "session": session.to_info().model_dump(mode="json"),
    }
