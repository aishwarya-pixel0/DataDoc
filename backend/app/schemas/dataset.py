from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SessionInfo(BaseModel):
    session_id: str
    filename: str
    file_type: str
    sheet_name: Optional[str] = None
    delimiter: Optional[str] = None
    encoding: Optional[str] = None
    rows: int
    columns: int
    original_rows: int
    original_columns: int
    current_version: int
    history_length: int
    can_undo: bool
    can_redo: bool
    created_at: datetime
    last_accessed: datetime
    expires_at: datetime


class DatasetPreviewResponse(BaseModel):
    session: SessionInfo
    columns: List[str]
    dtypes: Dict[str, str]
    records: List[Dict[str, Any]]
    page: int
    page_size: int
    total_rows: int
    total_pages: int


class ExcelSheetsResponse(BaseModel):
    filename: str
    sheets: List[str]


class DemoDatasetInfo(BaseModel):
    id: str
    name: str
    filename: str
    description: str
    rows: int
    columns: int
    target_column: str
    problem_type: str
    highlighted_issues: List[str]


class DatasetComparisonResponse(BaseModel):
    original_shape: Dict[str, int]
    current_shape: Dict[str, int]
    added_columns: List[str]
    removed_columns: List[str]
    common_columns: List[str]
    missing_before: int
    missing_after: int
    duplicates_before: int
    duplicates_after: int
    column_changes: List[Dict[str, Any]]
    original_preview: List[Dict[str, Any]]
    current_preview: List[Dict[str, Any]]
