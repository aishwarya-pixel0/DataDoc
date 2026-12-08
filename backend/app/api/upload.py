from typing import Optional
from fastapi import APIRouter, File, Form, Query, UploadFile

from app.schemas.dataset import (
    DatasetComparisonResponse,
    DatasetPreviewResponse,
    DemoDatasetInfo,
    ExcelSheetsResponse,
    SessionInfo,
)
from app.services.dataset_service import dataset_service
from app.services.quality_service import evaluate_data_quality

router = APIRouter(prefix="/datasets", tags=["Datasets"])


@router.post("/excel-sheets", response_model=ExcelSheetsResponse)
async def list_excel_sheets(file: UploadFile = File(...)) -> ExcelSheetsResponse:
    raw = await file.read()
    sheets = dataset_service.list_excel_sheets(raw, file.filename or "workbook.xlsx")
    return ExcelSheetsResponse(filename=file.filename or "workbook.xlsx", sheets=sheets)


@router.post("/upload", response_model=DatasetPreviewResponse)
async def upload_dataset(
    file: UploadFile = File(...),
    sheet_name: Optional[str] = Form(default=None),
    delimiter: Optional[str] = Form(default=None),
    replace_session_id: Optional[str] = Form(default=None),
) -> DatasetPreviewResponse:
    raw = await file.read()
    session = dataset_service.create_session_from_upload(
        raw_bytes=raw,
        filename=file.filename or "dataset.csv",
        sheet_name=sheet_name or None,
        delimiter_override=delimiter or None,
        replace_session_id=replace_session_id or None,
    )
    session.original_quality_snapshot = evaluate_data_quality(session.working_df)
    preview = dataset_service.get_preview(session.session_id, page=1, page_size=20)
    return DatasetPreviewResponse(**preview)


@router.get("/demos", response_model=list[DemoDatasetInfo])
def list_demos() -> list[DemoDatasetInfo]:
    return dataset_service.list_demo_datasets()


@router.post("/demo/{demo_id}", response_model=DatasetPreviewResponse)
def load_demo(demo_id: str) -> DatasetPreviewResponse:
    session = dataset_service.load_demo_dataset(demo_id)
    session.original_quality_snapshot = evaluate_data_quality(session.working_df)
    preview = dataset_service.get_preview(session.session_id, page=1, page_size=20)
    return DatasetPreviewResponse(**preview)


@router.get("/{session_id}/info", response_model=SessionInfo)
def get_session_info(session_id: str) -> SessionInfo:
    return dataset_service.get_session(session_id).to_info()


@router.get("/{session_id}/preview", response_model=DatasetPreviewResponse)
def preview_dataset(
    session_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> DatasetPreviewResponse:
    preview = dataset_service.get_preview(session_id, page=page, page_size=page_size)
    return DatasetPreviewResponse(**preview)


@router.get("/{session_id}/compare", response_model=DatasetComparisonResponse)
def compare_dataset(session_id: str) -> DatasetComparisonResponse:
    return DatasetComparisonResponse(**dataset_service.compare_with_original(session_id))


@router.delete("/{session_id}")
def delete_dataset(session_id: str) -> dict:
    dataset_service.delete_session(session_id)
    return {"deleted": True, "session_id": session_id}
