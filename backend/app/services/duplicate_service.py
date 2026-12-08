from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from app.core.exceptions import InvalidOperationError
from app.services.profiling_service import _ID_HINTS
from app.utils.serialization import sanitize_dataframe_records, sanitize_for_json


def analyze_duplicates(
    df: pd.DataFrame,
    subset_columns: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Detect exact duplicates, subset-column duplicates, and potential duplicate identifiers."""
    n_rows = int(len(df))
    exact_dup_mask = df.duplicated(keep=False)
    exact_extra_count = int(df.duplicated(keep="first").sum())

    cols = [c for c in (subset_columns or []) if c in df.columns]
    if cols:
        active_mask = df.duplicated(subset=cols, keep=False)
        extra_count = int(df.duplicated(subset=cols, keep="first").sum())
    else:
        active_mask = exact_dup_mask
        extra_count = exact_extra_count

    # Group duplicate rows for inspection (up to 40 groups)
    groups: List[Dict[str, Any]] = []
    if active_mask.any():
        dup_df = df[active_mask].copy()
        dup_df["__row_index__"] = dup_df.index.tolist()
        group_cols = cols if cols else list(df.columns)
        grouped = dup_df.groupby(group_cols, dropna=False, sort=False)
        for gid, (_, grp_df) in enumerate(grouped):
            if len(groups) >= 40:
                break
            indices = grp_df["__row_index__"].tolist()
            records = sanitize_dataframe_records(grp_df)
            groups.append(
                {
                    "group_id": f"dup_grp_{gid + 1}",
                    "count": int(len(indices)),
                    "row_indices": [int(i) for i in indices],
                    "records": records,
                }
            )

    # Detect potential identifier columns that contain duplicate values
    potential_id_duplicates: List[Dict[str, Any]] = []
    for col in df.columns:
        col_lower = str(col).lower()
        is_id_name = any(
            col_lower == h or col_lower.endswith(f"_{h}") or col_lower.startswith(f"{h}_")
            for h in _ID_HINTS
        )
        non_null = df[col].dropna()
        if len(non_null) >= 5:
            uniq_ratio = non_null.nunique() / len(non_null)
            dup_cnt = int(non_null.duplicated().sum())
            if dup_cnt > 0 and (is_id_name or uniq_ratio >= 0.85):
                sample_dups = (
                    non_null[non_null.duplicated(keep=False)].astype(str).value_counts().head(5).to_dict()
                )
                potential_id_duplicates.append(
                    {
                        "column": col,
                        "duplicate_id_count": dup_cnt,
                        "uniqueness_pct": round(uniq_ratio * 100, 2),
                        "sample_repeated_ids": sample_dups,
                    }
                )

    return sanitize_for_json(
        {
            "summary": {
                "total_rows": n_rows,
                "exact_duplicate_extra_rows": exact_extra_count,
                "exact_duplicate_involved_rows": int(exact_dup_mask.sum()),
                "active_subset_columns": cols,
                "active_duplicate_extra_rows": extra_count,
                "active_duplicate_involved_rows": int(active_mask.sum()),
                "duplicate_pct": round((extra_count / max(1, n_rows)) * 100, 2),
                "duplicate_groups_count": len(groups),
            },
            "groups": groups,
            "potential_duplicate_identifiers": potential_id_duplicates,
            "note": (
                "Duplicate observations are not automatically errors. In longitudinal studies, "
                "transaction logs, or repeated measurements, identical rows can be completely valid."
            ),
        }
    )


def apply_duplicate_treatment(
    df: pd.DataFrame,
    action: str,
    subset_columns: Optional[List[str]] = None,
    row_indices: Optional[List[int]] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any], str]:
    """Preview or apply duplicate removal strategies and generate Python code."""
    cols = [c for c in (subset_columns or []) if c in df.columns]
    if subset_columns and len(cols) != len(subset_columns):
        missing = [c for c in subset_columns if c not in df.columns]
        raise InvalidOperationError(f"Column(s) not found: {', '.join(missing)}")

    rows_before = int(len(df))
    out = df.copy()
    subset_arg = f"subset={cols!r}, " if cols else ""

    if action == "keep_first":
        out = out.drop_duplicates(subset=cols or None, keep="first").reset_index(drop=True)
        code = f"df = df.drop_duplicates({subset_arg}keep='first').reset_index(drop=True)"
    elif action == "keep_last":
        out = out.drop_duplicates(subset=cols or None, keep="last").reset_index(drop=True)
        code = f"df = df.drop_duplicates({subset_arg}keep='last').reset_index(drop=True)"
    elif action == "remove_all_duplicates":
        # Remove every row belonging to duplicate groups (keep=False)
        out = out.drop_duplicates(subset=cols or None, keep=False).reset_index(drop=True)
        code = f"df = df.drop_duplicates({subset_arg}keep=False).reset_index(drop=True)"
    elif action == "remove_selected":
        indices = sorted({int(i) for i in (row_indices or []) if 0 <= int(i) < rows_before})
        if not indices:
            raise InvalidOperationError("Select at least one valid row index to remove.")
        out = out.drop(index=indices).reset_index(drop=True)
        code = f"df = df.drop(index={indices!r}).reset_index(drop=True)"
    else:
        raise InvalidOperationError(f"Unsupported duplicate action '{action}'.")

    rows_after = int(len(out))
    removed = rows_before - rows_after

    impact = sanitize_for_json(
        {
            "action": action,
            "subset_columns": cols,
            "rows_before": rows_before,
            "rows_after": rows_after,
            "rows_removed": removed,
            "removal_pct": round((removed / max(1, rows_before)) * 100, 2),
            "remaining_exact_duplicates": int(out.duplicated().sum()),
            "preview_after": sanitize_dataframe_records(out.head(15)),
        }
    )
    return out, impact, code
