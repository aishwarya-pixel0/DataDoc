import math
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_for_json(value: Any) -> Any:
    """Recursively convert NumPy/Pandas types and non-finite floats into JSON-safe values."""
    if value is None:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        fval = float(value)
        if math.isnan(fval) or math.isinf(fval):
            return None
        return fval
    if isinstance(value, (pd.Timestamp, datetime, date)):
        if pd.isna(value):
            return None
        return value.isoformat()
    if value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, np.ndarray):
        return [sanitize_for_json(item) for item in value.tolist()]
    if isinstance(value, dict):
        return {str(k): sanitize_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [sanitize_for_json(item) for item in value]
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def sanitize_dataframe_records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Convert a DataFrame slice into JSON-safe record dictionaries."""
    if df.empty:
        return []
    records = df.to_dict(orient="records")
    return [sanitize_for_json(row) for row in records]


def sanitize_csv_cell(value: Any) -> Any:
    """Protect exported CSV cells against spreadsheet formula injection."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def sanitize_dataframe_for_csv_export(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the DataFrame with string cells escaped against formula injection."""
    out = df.copy()
    object_cols = out.select_dtypes(include=["object", "string"]).columns
    for col in object_cols:
        out[col] = out[col].map(sanitize_csv_cell)
    return out


def safe_filename(filename: str, default: str = "dataset.csv") -> str:
    """Strip directory components and dangerous characters to prevent path traversal."""
    base = Path(filename or default).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned or default


def safe_python_repr(value: str) -> str:
    """Return a safe Python literal representation for column names in generated scripts."""
    return repr(str(value))
