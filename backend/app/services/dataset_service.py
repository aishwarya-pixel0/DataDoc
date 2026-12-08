from __future__ import annotations

import csv
import io
import math
import shutil
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
import pandas as pd
from charset_normalizer import from_bytes

from app.core.config import settings
from app.core.exceptions import (
    FileTooLargeError,
    InvalidDatasetError,
    SessionNotFoundError,
    UnsupportedFileTypeError,
)
from app.schemas.dataset import DemoDatasetInfo, SessionInfo
from app.services.history_service import HistoryManager
from app.utils.serialization import safe_filename, sanitize_dataframe_records, sanitize_for_json

DEMO_DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "demo"


@dataclass
class DatasetSession:
    session_id: str
    filename: str
    file_type: str
    working_df: pd.DataFrame
    history: HistoryManager
    sheet_name: Optional[str] = None
    delimiter: Optional[str] = None
    encoding: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_accessed: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    original_rows: int = 0
    original_columns: int = 0
    validation_rules: List[Dict[str, Any]] = field(default_factory=list)
    dismissed_recommendations: set[str] = field(default_factory=set)
    applied_recommendations: set[str] = field(default_factory=set)
    original_quality_snapshot: Optional[Dict[str, Any]] = None
    ml_experiments: List[Dict[str, Any]] = field(default_factory=list)

    def touch(self) -> None:
        self.last_accessed = datetime.now(timezone.utc)

    def to_info(self) -> SessionInfo:
        expires_at = self.last_accessed + timedelta(minutes=settings.SESSION_TTL_MINUTES)
        return SessionInfo(
            session_id=self.session_id,
            filename=self.filename,
            file_type=self.file_type,
            sheet_name=self.sheet_name,
            delimiter=self.delimiter,
            encoding=self.encoding,
            rows=int(len(self.working_df)),
            columns=int(self.working_df.shape[1]),
            original_rows=int(self.original_rows),
            original_columns=int(self.original_columns),
            current_version=self.history.current_version,
            history_length=len(self.history.entries),
            can_undo=self.history.can_undo(),
            can_redo=self.history.can_redo(),
            created_at=self.created_at,
            last_accessed=self.last_accessed,
            expires_at=expires_at,
        )


class DatasetService:
    """Manages isolated dataset upload, parsing, demo loading, session lifecycle, and previews."""

    def __init__(self) -> None:
        self._sessions: Dict[str, DatasetSession] = {}
        self._lock = threading.RLock()

    def cleanup_expired_sessions(self) -> int:
        now = datetime.now(timezone.utc)
        ttl = timedelta(minutes=settings.SESSION_TTL_MINUTES)
        removed = 0
        with self._lock:
            expired_ids = [
                sid for sid, sess in self._sessions.items() if (now - sess.last_accessed) > ttl
            ]
            for sid in expired_ids:
                sess = self._sessions.pop(sid)
                sess.history.cleanup()
                removed += 1
        return removed

    def _detect_encoding(self, raw_bytes: bytes) -> str:
        sample = raw_bytes[:100_000]
        if sample.startswith(b"\xef\xbb\xbf"):
            return "utf-8-sig"
        best = from_bytes(sample).best()
        if best and best.encoding:
            return best.encoding
        return "utf-8"

    def _detect_csv_delimiter(self, text_sample: str) -> str:
        lines = [line for line in text_sample.splitlines()[:25] if line.strip()]
        sample_block = "\n".join(lines)
        if not sample_block:
            return ","
        try:
            dialect = csv.Sniffer().sniff(sample_block, delimiters=",;\t|")
            return dialect.delimiter
        except csv.Error:
            counts = {d: sample_block.count(d) for d in [",", ";", "\t", "|"]}
            best = max(counts, key=counts.get)
            return best if counts[best] > 0 else ","

    def list_excel_sheets(self, raw_bytes: bytes, filename: str) -> List[str]:
        if not filename.lower().endswith(".xlsx"):
            raise UnsupportedFileTypeError(filename)
        try:
            wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
            sheets = list(wb.sheetnames)
            wb.close()
            if not sheets:
                raise InvalidDatasetError("The uploaded Excel workbook contains no worksheets.")
            return sheets
        except InvalidDatasetError:
            raise
        except Exception as exc:
            raise InvalidDatasetError(f"Failed to read Excel worksheets: {exc}") from exc

    def _parse_uploaded_bytes(
        self,
        raw_bytes: bytes,
        filename: str,
        sheet_name: Optional[str] = None,
        delimiter_override: Optional[str] = None,
    ) -> Tuple[pd.DataFrame, str, Optional[str], Optional[str], Optional[str]]:
        if len(raw_bytes) == 0:
            raise InvalidDatasetError("The uploaded file is empty (0 bytes).")
        if len(raw_bytes) > settings.max_upload_bytes:
            size_mb = len(raw_bytes) / (1024 * 1024)
            raise FileTooLargeError(size_mb=size_mb, max_mb=settings.MAX_UPLOAD_SIZE_MB)

        lower = filename.lower()
        if lower.endswith(".csv"):
            encoding = self._detect_encoding(raw_bytes)
            try:
                decoded = raw_bytes.decode(encoding, errors="replace")
            except LookupError:
                encoding = "utf-8"
                decoded = raw_bytes.decode("utf-8", errors="replace")
            delimiter = delimiter_override or self._detect_csv_delimiter(decoded[:20_000])
            try:
                df = pd.read_csv(io.StringIO(decoded), sep=delimiter, engine="python")
            except Exception as exc:
                raise InvalidDatasetError(f"Unable to parse CSV file: {exc}") from exc
            return df, "csv", None, delimiter, encoding

        if lower.endswith(".xlsx"):
            sheets = self.list_excel_sheets(raw_bytes, filename)
            selected_sheet = sheet_name or sheets[0]
            if selected_sheet not in sheets:
                raise InvalidDatasetError(
                    f"Worksheet '{selected_sheet}' not found. Available sheets: {', '.join(sheets)}"
                )
            try:
                df = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=selected_sheet, engine="openpyxl")
            except Exception as exc:
                raise InvalidDatasetError(f"Unable to parse Excel worksheet '{selected_sheet}': {exc}") from exc
            return df, "xlsx", selected_sheet, None, None

        raise UnsupportedFileTypeError(filename)

    def _validate_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.shape[1] == 0:
            raise InvalidDatasetError("The uploaded dataset contains no columns.")
        if df.empty or len(df) == 0:
            raise InvalidDatasetError("The uploaded dataset contains no data rows.")
        # Normalize column names to clean strings while keeping uniqueness
        seen: Dict[str, int] = {}
        clean_cols: List[str] = []
        for idx, col in enumerate(df.columns):
            base = str(col).strip()
            if not base or base.startswith("Unnamed:"):
                base = f"Column_{idx + 1}"
            if base in seen:
                seen[base] += 1
                base = f"{base}_{seen[base]}"
            else:
                seen[base] = 0
            clean_cols.append(base)
        out = df.copy()
        out.columns = clean_cols
        return out

    def create_session_from_upload(
        self,
        raw_bytes: bytes,
        filename: str,
        sheet_name: Optional[str] = None,
        delimiter_override: Optional[str] = None,
        replace_session_id: Optional[str] = None,
    ) -> DatasetSession:
        self.cleanup_expired_sessions()
        clean_name = safe_filename(filename)
        df, file_type, selected_sheet, delimiter, encoding = self._parse_uploaded_bytes(
            raw_bytes, clean_name, sheet_name=sheet_name, delimiter_override=delimiter_override
        )
        df = self._validate_dataframe(df)

        if replace_session_id:
            self.delete_session(replace_session_id, ignore_missing=True)

        session_id = uuid.uuid4().hex[:16]
        session_dir = settings.storage_path / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        history = HistoryManager(session_dir=session_dir)
        history.save_original(df)

        session = DatasetSession(
            session_id=session_id,
            filename=clean_name,
            file_type=file_type,
            working_df=df,
            history=history,
            sheet_name=selected_sheet,
            delimiter=delimiter,
            encoding=encoding,
            original_rows=int(len(df)),
            original_columns=int(df.shape[1]),
        )
        with self._lock:
            self._sessions[session_id] = session
        return session

    def list_demo_datasets(self) -> List[DemoDatasetInfo]:
        return [
            DemoDatasetInfo(
                id="student_performance",
                name="Student Performance Dataset",
                filename="student_performance.csv",
                description=(
                    "Academic performance dataset with attendance, study hours, previous scores, "
                    "and intentional quality issues (missing values, outliers, duplicate records, "
                    "constant column, collinear features, and inconsistent category casing)."
                ),
                rows=255,
                columns=13,
                target_column="Final_Score",
                problem_type="Regression & Classification (Final_Score / Performance_Tier)",
                highlighted_issues=[
                    "Missing values in Study_Hours_Per_Week, Attendance_Pct, Department",
                    "Extreme outliers in Age (-2, 94) and Study_Hours_Per_Week (112)",
                    "5 exact duplicate rows + duplicate Student_IDs",
                    "Inconsistent casing & whitespace in Department ('computer science', 'CS')",
                    "Constant column (Campus_Code) & collinear Previous_Score/Assignment_Score",
                ],
            ),
            DemoDatasetInfo(
                id="loan_approval",
                name="Loan Approval Classification Dataset",
                filename="loan_approval_classification.csv",
                description=(
                    "Imbalanced financial classification dataset (~82% Approved vs ~18% Rejected) "
                    "containing income skew, extreme outliers, missing credit scores, duplicates, "
                    "and redundant monthly/annual income features."
                ),
                rows=324,
                columns=11,
                target_column="Loan_Status",
                problem_type="Imbalanced Binary Classification",
                highlighted_issues=[
                    "Class imbalance (~4.5:1 ratio) in Loan_Status",
                    "High skewness and extreme values in Annual_Income and Loan_Amount",
                    "Missing values in Credit_Score, Employment_Years, Property_Area",
                    "Strong multicollinearity between Annual_Income and Monthly_Income_Approx",
                    "Constant column (Record_Source) and identifier column (Applicant_ID)",
                ],
            ),
        ]

    def load_demo_dataset(self, demo_id: str) -> DatasetSession:
        mapping = {
            "student_performance": "student_performance.csv",
            "loan_approval": "loan_approval_classification.csv",
        }
        if demo_id not in mapping:
            raise InvalidDatasetError(f"Unknown demo dataset '{demo_id}'.")
        file_path = DEMO_DATA_DIR / mapping[demo_id]
        if not file_path.exists():
            raise InvalidDatasetError(f"Bundled demo file '{file_path.name}' is missing.")
        raw_bytes = file_path.read_bytes()
        return self.create_session_from_upload(raw_bytes=raw_bytes, filename=mapping[demo_id])

    def get_session(self, session_id: str) -> DatasetSession:
        self.cleanup_expired_sessions()
        with self._lock:
            session = self._sessions.get(session_id)
            if not session:
                raise SessionNotFoundError(session_id)
            session.touch()
            return session

    def delete_session(self, session_id: str, ignore_missing: bool = False) -> bool:
        with self._lock:
            session = self._sessions.pop(session_id, None)
            if not session:
                if ignore_missing:
                    return False
                raise SessionNotFoundError(session_id)
            session.history.cleanup()
            return True

    def get_preview(self, session_id: str, page: int = 1, page_size: int = 20) -> Dict[str, Any]:
        session = self.get_session(session_id)
        df = session.working_df
        total_rows = int(len(df))
        page_size = max(1, min(page_size, 200))
        total_pages = max(1, math.ceil(total_rows / page_size))
        page = max(1, min(page, total_pages))
        start = (page - 1) * page_size
        end = start + page_size
        slice_df = df.iloc[start:end]

        return {
            "session": session.to_info(),
            "columns": list(df.columns),
            "dtypes": {str(col): str(dtype) for col, dtype in df.dtypes.items()},
            "records": sanitize_dataframe_records(slice_df),
            "page": page,
            "page_size": page_size,
            "total_rows": total_rows,
            "total_pages": total_pages,
        }

    def compare_with_original(self, session_id: str) -> Dict[str, Any]:
        session = self.get_session(session_id)
        orig = session.history.load_original()
        curr = session.working_df

        orig_cols = set(orig.columns)
        curr_cols = set(curr.columns)
        added = [c for c in curr.columns if c not in orig_cols]
        removed = [c for c in orig.columns if c not in curr_cols]
        common = [c for c in curr.columns if c in orig_cols]

        column_changes: List[Dict[str, Any]] = []
        for col in common:
            orig_missing = int(orig[col].isna().sum())
            curr_missing = int(curr[col].isna().sum())
            orig_dtype = str(orig[col].dtype)
            curr_dtype = str(curr[col].dtype)
            if orig_missing != curr_missing or orig_dtype != curr_dtype or orig[col].nunique() != curr[col].nunique():
                column_changes.append(
                    {
                        "column": col,
                        "dtype_before": orig_dtype,
                        "dtype_after": curr_dtype,
                        "missing_before": orig_missing,
                        "missing_after": curr_missing,
                        "unique_before": int(orig[col].nunique(dropna=True)),
                        "unique_after": int(curr[col].nunique(dropna=True)),
                    }
                )

        return sanitize_for_json(
            {
                "original_shape": {"rows": int(len(orig)), "columns": int(orig.shape[1])},
                "current_shape": {"rows": int(len(curr)), "columns": int(curr.shape[1])},
                "added_columns": added,
                "removed_columns": removed,
                "common_columns": common,
                "missing_before": int(orig.isna().sum().sum()),
                "missing_after": int(curr.isna().sum().sum()),
                "duplicates_before": int(orig.duplicated().sum()),
                "duplicates_after": int(curr.duplicated().sum()),
                "column_changes": column_changes,
                "original_preview": sanitize_dataframe_records(orig.head(10)),
                "current_preview": sanitize_dataframe_records(curr.head(10)),
            }
        )

    def clear_all_sessions(self) -> None:
        with self._lock:
            for sid in list(self._sessions.keys()):
                sess = self._sessions.pop(sid)
                sess.history.cleanup()
        if settings.storage_path.exists():
            shutil.rmtree(settings.storage_path, ignore_errors=True)
            settings.storage_path.mkdir(parents=True, exist_ok=True)


dataset_service = DatasetService()
