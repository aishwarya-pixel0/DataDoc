from typing import Any, Dict, List, Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.code_generator import generate_preprocessing_script
from app.services.dataset_service import dataset_service
from app.services.preprocessing_service import OPERATION_METADATA, execute_transformation

router = APIRouter(prefix="/preprocessing", tags=["Interactive Preprocessing & History"])


class TransformationPayload(BaseModel):
    operation: str
    columns: List[str] = Field(default_factory=list)
    params: Dict[str, Any] = Field(default_factory=dict)


@router.get("/operations")
def list_operations() -> dict:
    return {"operations": OPERATION_METADATA}


@router.post("/{session_id}/preview")
def preview_transformation(session_id: str, payload: TransformationPayload) -> dict:
    session = dataset_service.get_session(session_id)
    _, preview, code = execute_transformation(
        df=session.working_df,
        operation=payload.operation,
        columns=payload.columns,
        params=payload.params,
    )
    return {"preview": preview, "python_code": code}


@router.post("/{session_id}/apply")
def apply_transformation(session_id: str, payload: TransformationPayload) -> dict:
    session = dataset_service.get_session(session_id)
    new_df, preview, code = execute_transformation(
        df=session.working_df,
        operation=payload.operation,
        columns=payload.columns,
        params=payload.params,
    )
    entry = session.history.record_operation(
        df_before=session.working_df,
        df_after=new_df,
        operation_type=payload.operation,
        description=f"{preview['title']} on {', '.join(payload.columns) or 'dataset'}",
        affected_columns=payload.columns,
        parameters=payload.params,
        affected_records=preview["affected_records"],
        python_code=code,
    )
    session.working_df = new_df
    return {
        "applied": True,
        "preview": preview,
        "operation_id": entry.operation_id,
        "session": session.to_info().model_dump(mode="json"),
    }


@router.get("/{session_id}/history")
def get_history(session_id: str) -> dict:
    session = dataset_service.get_session(session_id)
    return {
        "session": session.to_info().model_dump(mode="json"),
        "timeline": session.history.get_timeline(),
    }


@router.post("/{session_id}/undo")
def undo_transformation(session_id: str) -> dict:
    session = dataset_service.get_session(session_id)
    session.working_df = session.history.undo(session.working_df)
    return {
        "undone": True,
        "session": session.to_info().model_dump(mode="json"),
        "timeline": session.history.get_timeline(),
    }


@router.post("/{session_id}/redo")
def redo_transformation(session_id: str) -> dict:
    session = dataset_service.get_session(session_id)
    session.working_df = session.history.redo()
    return {
        "redone": True,
        "session": session.to_info().model_dump(mode="json"),
        "timeline": session.history.get_timeline(),
    }


@router.post("/{session_id}/restore-original")
def restore_original(session_id: str) -> dict:
    session = dataset_service.get_session(session_id)
    restored_df, entry = session.history.restore_original(session.working_df)
    session.working_df = restored_df
    return {
        "restored": True,
        "operation_id": entry.operation_id,
        "session": session.to_info().model_dump(mode="json"),
        "timeline": session.history.get_timeline(),
    }


@router.get("/{session_id}/code")
def get_generated_code(session_id: str) -> dict:
    session = dataset_service.get_session(session_id)
    return generate_preprocessing_script(session)
