from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.utils.serialization import sanitize_for_json

_ID_HINTS = ("id", "uuid", "guid", "code", "key", "token", "ssn", "account")


def _detect_mixed_types(series: pd.Series) -> Dict[str, Any]:
    """Detect whether an object series contains mixed value types or numeric-looking strings."""
    non_null = series.dropna()
    if non_null.empty:
        return {"is_mixed": False, "detected_types": [], "invalid_numeric_count": 0}

    sample = non_null.iloc[:1500]
    type_names = set()
    for val in sample:
        if isinstance(val, bool):
            type_names.add("boolean")
        elif isinstance(val, (int, float, np.number)):
            type_names.add("number")
        else:
            s = str(val).strip()
            try:
                float(s)
                type_names.add("numeric_string")
            except ValueError:
                type_names.add("text")

    has_numeric_like = "number" in type_names or "numeric_string" in type_names
    has_text = "text" in type_names
    invalid_numeric_count = 0
    if has_numeric_like and has_text:
        coerced = pd.to_numeric(non_null, errors="coerce")
        invalid_numeric_count = int(coerced.isna().sum())

    return {
        "is_mixed": len(type_names) > 1 and (has_numeric_like and has_text),
        "detected_types": sorted(type_names),
        "invalid_numeric_count": invalid_numeric_count,
    }


def _detect_inconsistent_categories(series: pd.Series) -> List[Dict[str, Any]]:
    """Find categorical values that collapse to the same normalized string (trim + lowercase)."""
    non_null = series.dropna().astype(str)
    if non_null.empty:
        return []
    groups: Dict[str, set[str]] = defaultdict(set)
    for val in non_null.unique():
        norm = " ".join(val.strip().lower().split())
        if norm:
            groups[norm].add(val)
    inconsistencies = []
    for norm, variants in groups.items():
        if len(variants) > 1:
            inconsistencies.append(
                {"normalized": norm, "variants": sorted(variants)}
            )
    return inconsistencies[:20]


def _classify_column_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_numeric_dtype(series):
        return "numerical"

    non_null = series.dropna()
    if non_null.empty:
        return "categorical"

    # Check for boolean-like string pairs
    lowered = {str(v).strip().lower() for v in non_null.unique()[:20]}
    if lowered and lowered.issubset({"true", "false", "yes", "no", "0", "1"}) and len(lowered) <= 2:
        return "boolean"

    # Check if column looks like dates (heuristic on sample)
    sample = non_null.astype(str).iloc[:100]
    parsed_dates = pd.to_datetime(sample, errors="coerce", format="mixed")
    if parsed_dates.notna().mean() >= 0.85 and sample.str.contains(r"[-/:T]").mean() >= 0.6:
        return "datetime"

    return "categorical"


def profile_dataset(df: pd.DataFrame, max_plot_points: int = 1500) -> Dict[str, Any]:
    """Compute dataset-level and column-level statistical profiles and chart payloads."""
    n_rows, n_cols = df.shape
    total_cells = max(1, n_rows * n_cols)
    memory_bytes = int(df.memory_usage(deep=True).sum())

    numerical_cols: List[str] = []
    categorical_cols: List[str] = []
    boolean_cols: List[str] = []
    datetime_cols: List[str] = []
    constant_cols: List[str] = []
    unique_cols: List[str] = []
    potential_id_cols: List[str] = []

    column_profiles: List[Dict[str, Any]] = []
    missing_chart_rows: List[Dict[str, Any]] = []

    for col in df.columns:
        series = df[col]
        col_kind = _classify_column_type(series)
        if col_kind == "numerical":
            numerical_cols.append(col)
        elif col_kind == "boolean":
            boolean_cols.append(col)
        elif col_kind == "datetime":
            datetime_cols.append(col)
        else:
            categorical_cols.append(col)

        missing_count = int(series.isna().sum())
        non_null_count = int(n_rows - missing_count)
        missing_pct = round((missing_count / n_rows) * 100, 2) if n_rows > 0 else 0.0
        unique_count = int(series.nunique(dropna=True))

        is_empty = non_null_count == 0
        is_constant = (not is_empty) and (unique_count <= 1)
        is_all_unique = non_null_count > 0 and unique_count == non_null_count

        if is_constant:
            constant_cols.append(col)
        if is_all_unique:
            unique_cols.append(col)

        col_lower = str(col).lower()
        looks_like_id_name = any(
            col_lower == h or col_lower.endswith(f"_{h}") or col_lower.startswith(f"{h}_")
            for h in _ID_HINTS
        )
        if non_null_count >= 5 and (
            (is_all_unique and (col_kind in {"categorical", "numerical"} and (looks_like_id_name or col_kind == "categorical")))
            or (looks_like_id_name and unique_count / max(1, non_null_count) >= 0.9)
        ):
            potential_id_cols.append(col)

        mixed_info = _detect_mixed_types(series) if col_kind == "categorical" else {
            "is_mixed": False,
            "detected_types": [col_kind],
            "invalid_numeric_count": 0,
        }

        profile: Dict[str, Any] = {
            "column": col,
            "inferred_type": col_kind,
            "pandas_dtype": str(series.dtype),
            "total_count": n_rows,
            "non_null_count": non_null_count,
            "missing_count": missing_count,
            "missing_pct": missing_pct,
            "unique_count": unique_count,
            "is_empty": is_empty,
            "is_constant": is_constant,
            "is_all_unique": is_all_unique,
            "is_potential_id": col in potential_id_cols,
            "mixed_types": mixed_info,
        }

        if col_kind == "numerical":
            clean_num = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
            if clean_num.empty:
                profile["numerical_stats"] = None
                profile["chart"] = None
            else:
                q1 = float(clean_num.quantile(0.25))
                median = float(clean_num.median())
                q3 = float(clean_num.quantile(0.75))
                iqr = q3 - q1
                mode_series = clean_num.mode()
                mode_val = float(mode_series.iloc[0]) if not mode_series.empty else None
                var_val = float(clean_num.var(ddof=1)) if len(clean_num) > 1 else 0.0
                std_val = float(clean_num.std(ddof=1)) if len(clean_num) > 1 else 0.0
                skew_val = float(clean_num.skew()) if len(clean_num) > 2 and std_val > 0 else 0.0
                kurt_val = float(clean_num.kurt()) if len(clean_num) > 3 and std_val > 0 else 0.0

                profile["numerical_stats"] = {
                    "mean": float(clean_num.mean()),
                    "median": median,
                    "mode": mode_val,
                    "min": float(clean_num.min()),
                    "max": float(clean_num.max()),
                    "variance": var_val,
                    "std": std_val,
                    "q1": q1,
                    "q3": q3,
                    "iqr": iqr,
                    "skewness": skew_val,
                    "kurtosis": kurt_val,
                    "zero_count": int((clean_num == 0).sum()),
                    "negative_count": int((clean_num < 0).sum()),
                }

                # Histogram + Boxplot payload
                sampled = clean_num.sample(n=min(len(clean_num), max_plot_points), random_state=42)
                if clean_num.nunique() <= 1:
                    hist_counts = [int(len(clean_num))]
                    val0 = float(clean_num.iloc[0])
                    hist_edges = [val0 - 0.5, val0 + 0.5]
                else:
                    bins = min(25, max(5, int(np.sqrt(len(clean_num)))))
                    counts, edges = np.histogram(clean_num.to_numpy(), bins=bins)
                    hist_counts = counts.tolist()
                    hist_edges = edges.tolist()

                profile["chart"] = {
                    "kind": "numerical",
                    "histogram": {"counts": hist_counts, "edges": hist_edges},
                    "box_values": sampled.tolist(),
                }
        else:
            non_null_cat = series.dropna().astype(str)
            vc = non_null_cat.value_counts()
            top_categories = [
                {
                    "category": str(cat),
                    "count": int(cnt),
                    "percentage": round((int(cnt) / max(1, non_null_count)) * 100, 2),
                }
                for cat, cnt in vc.head(20).items()
            ]
            other_count = int(vc.iloc[20:].sum()) if len(vc) > 20 else 0
            inconsistent = _detect_inconsistent_categories(series) if col_kind == "categorical" else []
            cardinality_ratio = round(unique_count / max(1, non_null_count), 4) if non_null_count > 0 else 0.0

            profile["categorical_stats"] = {
                "unique_categories": unique_count,
                "most_frequent": str(vc.index[0]) if not vc.empty else None,
                "most_frequent_count": int(vc.iloc[0]) if not vc.empty else 0,
                "frequencies": top_categories,
                "other_count": other_count,
                "cardinality_level": (
                    "constant"
                    if unique_count <= 1
                    else "low"
                    if unique_count <= 10
                    else "medium"
                    if unique_count <= 30
                    else "high"
                ),
                "cardinality_ratio": cardinality_ratio,
                "inconsistent_categories": inconsistent,
            }
            profile["chart"] = {
                "kind": "categorical",
                "labels": [item["category"] for item in top_categories[:15]],
                "counts": [item["count"] for item in top_categories[:15]],
            }

        missing_chart_rows.append(
            {"column": col, "missing_count": missing_count, "missing_pct": missing_pct}
        )
        column_profiles.append(profile)

    missing_total = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())

    summary = {
        "row_count": int(n_rows),
        "column_count": int(n_cols),
        "memory_usage_bytes": memory_bytes,
        "memory_usage_mb": round(memory_bytes / (1024 * 1024), 4),
        "numerical_columns": numerical_cols,
        "categorical_columns": categorical_cols,
        "boolean_columns": boolean_cols,
        "datetime_columns": datetime_cols,
        "numerical_count": len(numerical_cols),
        "categorical_count": len(categorical_cols),
        "boolean_count": len(boolean_cols),
        "datetime_count": len(datetime_cols),
        "missing_values_total": missing_total,
        "missing_cells_pct": round((missing_total / total_cells) * 100, 2),
        "duplicate_rows": duplicate_rows,
        "duplicate_rows_pct": round((duplicate_rows / max(1, n_rows)) * 100, 2),
        "constant_columns": constant_cols,
        "unique_value_columns": unique_cols,
        "potential_identifier_columns": potential_id_cols,
    }

    return sanitize_for_json(
        {
            "summary": summary,
            "columns": column_profiles,
            "missing_distribution": sorted(
                missing_chart_rows, key=lambda item: item["missing_count"], reverse=True
            ),
        }
    )
