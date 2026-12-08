from __future__ import annotations

import shutil
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from app.core.config import settings
from app.core.exceptions import InvalidOperationError
from app.utils.serialization import sanitize_for_json


@dataclass
class HistoryEntry:
    operation_id: str
    version: int
    previous_version: int
    operation_type: str
    description: str
    affected_columns: List[str]
    parameters: Dict[str, Any]
    timestamp: str
    affected_records: int
    python_code: str
    row_count_before: int
    row_count_after: int
    col_count_before: int
    col_count_after: int


class HistoryManager:
    """Memory-conscious, disk-backed bounded undo/redo history manager for a dataset session."""

    def __init__(self, session_dir: Path, max_versions: int = settings.MAX_HISTORY_VERSIONS) -> None:
        self.session_dir = session_dir
        self.versions_dir = session_dir / "versions"
        self.versions_dir.mkdir(parents=True, exist_ok=True)
        self.max_versions = max(2, max_versions)

        self.entries: List[HistoryEntry] = []
        self.redo_stack: List[Dict[str, Any]] = []
        self.current_version: int = 0

    def _snapshot_path(self, version: int) -> Path:
        return self.versions_dir / f"v{version}.pkl"

    def save_original(self, df: pd.DataFrame) -> None:
        df.to_pickle(self.session_dir / "original.pkl")
        df.to_pickle(self._snapshot_path(0))
        self.current_version = 0

    def load_original(self) -> pd.DataFrame:
        return pd.read_pickle(self.session_dir / "original.pkl")

    def load_version(self, version: int) -> pd.DataFrame:
        path = self._snapshot_path(version)
        if not path.exists():
            raise InvalidOperationError(
                f"Snapshot for version {version} is no longer retained (max history window: {self.max_versions})."
            )
        return pd.read_pickle(path)

    def record_operation(
        self,
        df_before: pd.DataFrame,
        df_after: pd.DataFrame,
        operation_type: str,
        description: str,
        affected_columns: List[str],
        parameters: Dict[str, Any],
        affected_records: int,
        python_code: str,
    ) -> HistoryEntry:
        # Clear redo branch when a new operation diverges
        for item in self.redo_stack:
            redo_path = Path(item["snapshot_path"])
            if redo_path.exists() and redo_path.parent == self.versions_dir:
                redo_path.unlink(missing_ok=True)
        self.redo_stack.clear()

        prev_version = self.current_version
        new_version = prev_version + 1
        df_after.to_pickle(self._snapshot_path(new_version))

        entry = HistoryEntry(
            operation_id=f"op_{uuid.uuid4().hex[:10]}",
            version=new_version,
            previous_version=prev_version,
            operation_type=operation_type,
            description=description,
            affected_columns=list(affected_columns),
            parameters=sanitize_for_json(parameters),
            timestamp=datetime.now(timezone.utc).isoformat(),
            affected_records=int(affected_records),
            python_code=python_code,
            row_count_before=int(len(df_before)),
            row_count_after=int(len(df_after)),
            col_count_before=int(df_before.shape[1]),
            col_count_after=int(df_after.shape[1]),
        )
        self.entries.append(entry)
        self.current_version = new_version
        self._prune_old_snapshots()
        return entry

    def _prune_old_snapshots(self) -> None:
        """Retain only the most recent max_versions snapshots on disk (plus version 0 original)."""
        snapshots = sorted(
            [p for p in self.versions_dir.glob("v*.pkl") if p.stem != "v0"],
            key=lambda p: int(p.stem[1:]),
        )
        excess = len(snapshots) - self.max_versions
        if excess > 0:
            for old_path in snapshots[:excess]:
                old_path.unlink(missing_ok=True)

    def can_undo(self) -> bool:
        if not self.entries:
            return False
        prev_v = self.entries[-1].previous_version
        return self._snapshot_path(prev_v).exists()

    def can_redo(self) -> bool:
        return len(self.redo_stack) > 0

    def undo(self, current_df: pd.DataFrame) -> pd.DataFrame:
        if not self.entries:
            raise InvalidOperationError("There are no transformations to undo.")
        last_entry = self.entries[-1]
        prev_path = self._snapshot_path(last_entry.previous_version)
        if not prev_path.exists():
            raise InvalidOperationError(
                "Previous snapshot was evicted due to history retention limits; use Restore Original instead."
            )
        # Save undone state path for redo
        undone_path = self._snapshot_path(last_entry.version)
        if not undone_path.exists():
            current_df.to_pickle(undone_path)
        self.entries.pop()
        self.redo_stack.append({"entry": last_entry, "snapshot_path": str(undone_path)})
        self.current_version = last_entry.previous_version
        return pd.read_pickle(prev_path)

    def redo(self) -> pd.DataFrame:
        if not self.redo_stack:
            raise InvalidOperationError("There are no undone transformations to redo.")
        item = self.redo_stack.pop()
        entry: HistoryEntry = item["entry"]
        snap_path = Path(item["snapshot_path"])
        if not snap_path.exists():
            raise InvalidOperationError("Redo snapshot is unavailable.")
        self.entries.append(entry)
        self.current_version = entry.version
        return pd.read_pickle(snap_path)

    def restore_original(self, current_df: pd.DataFrame) -> tuple[pd.DataFrame, HistoryEntry]:
        orig_df = self.load_original()
        entry = self.record_operation(
            df_before=current_df,
            df_after=orig_df,
            operation_type="restore_original",
            description="Restored working dataset back to original uploaded state",
            affected_columns=list(orig_df.columns),
            parameters={},
            affected_records=int(len(orig_df)),
            python_code="df = original_df.copy()",
        )
        return orig_df.copy(), entry

    def get_timeline(self) -> List[Dict[str, Any]]:
        return [
            {
                "operation_id": e.operation_id,
                "version": e.version,
                "previous_version": e.previous_version,
                "operation_type": e.operation_type,
                "description": e.description,
                "affected_columns": e.affected_columns,
                "parameters": e.parameters,
                "timestamp": e.timestamp,
                "affected_records": e.affected_records,
                "python_code": e.python_code,
                "row_count_before": e.row_count_before,
                "row_count_after": e.row_count_after,
                "col_count_before": e.col_count_before,
                "col_count_after": e.col_count_after,
            }
            for e in self.entries
        ]

    def cleanup(self) -> None:
        shutil.rmtree(self.session_dir, ignore_errors=True)
