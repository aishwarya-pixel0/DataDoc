from typing import Optional
from fastapi import APIRouter, Query

from app.services.dataset_service import dataset_service
from app.services.feature_service import analyze_features
from app.services.profiling_service import profile_dataset

router = APIRouter(prefix="/profiling", tags=["Profiling & Feature Analysis"])


@router.get("/{session_id}")
def get_dataset_profile(session_id: str) -> dict:
    session = dataset_service.get_session(session_id)
    return profile_dataset(session.working_df)


@router.get("/{session_id}/features")
def get_feature_analysis(
    session_id: str,
    correlation_threshold: float = Query(default=0.75, ge=0.1, le=0.99),
    multicollinearity_threshold: float = Query(default=0.85, ge=0.5, le=0.99),
    target_column: Optional[str] = Query(default=None),
) -> dict:
    session = dataset_service.get_session(session_id)
    return analyze_features(
        session.working_df,
        correlation_threshold=correlation_threshold,
        multicollinearity_threshold=multicollinearity_threshold,
        target_column=target_column,
    )
