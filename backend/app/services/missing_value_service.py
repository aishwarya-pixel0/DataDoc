from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.impute import KNNImputer

from app.core.exceptions import InvalidOperationError
from app.services.profiling_service import _classify_column_type
from app.utils.serialization import safe_python_repr, sanitize_dataframe_records, sanitize_for_json


def _has_iqr_outliers(series: pd.Series) -> bool:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 4:
        return False
    q1 = float(clean.quantile(0.25))
    q3 = float(clean.quantile(0.75))
    iqr = q3 - q1
    if iqr <= 0:
        return False
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    return bool(((clean < lower) | (clean > upper)).any())


def _recommend_missing_strategy(
    df: pd.DataFrame,
    col: str,
    missing_pct: float,
    has_temporal_order: bool,
) -> Dict[str, Any]:
    series = df[col]
    col_kind = _classify_column_type(series)

    if missing_pct >= 60.0:
        return {
            "column": col,
            "detected_issue": f"High missingness ({missing_pct:.1f}% missing)",
            "recommended_technique": "drop_columns",
            "recommended_label": "Remove Column",
            "statistical_reasoning": (
                f"'{col}' is missing {missing_pct:.1f}% of its values. Imputing a majority of values "
                "from a small observed subset introduces severe bias and artificially shrinks variance."
            ),
            "alternative_techniques": ["Constant value imputation ('Unknown' or sentinel + missingness indicator)", "KNN imputation (only if strong predictors exist)"],
            "potential_disadvantages": "Discards any domain signal present in the non-missing observations.",
            "inappropriate_conditions": "Do not drop if this column is a critical domain predictor or Missing Not At Random (MNAR) where missingness itself carries signal.",
        }

    if col_kind == "numerical":
        clean = pd.to_numeric(series, errors="coerce").dropna()
        skew = float(clean.skew()) if len(clean) > 2 else 0.0
        has_outliers = _has_iqr_outliers(series)

        if has_temporal_order:
            return {
                "column": col,
                "detected_issue": f"Numerical missingness ({missing_pct:.1f}%) in temporally ordered data",
                "recommended_technique": "interpolate",
                "recommended_label": "Linear Interpolation (or Forward Fill)",
                "statistical_reasoning": (
                    "When records follow a meaningful chronological sequence, linear interpolation estimates "
                    "missing values smoothly between neighboring timestamps without introducing global mean bias."
                ),
                "alternative_techniques": ["Forward fill (ffill)", "Backward fill (bfill)", "Median imputation"],
                "potential_disadvantages": "Assumes linear change between adjacent observations; cannot extrapolate accurately across large gaps.",
                "inappropriate_conditions": "Inappropriate if rows are unordered, shuffled, or represent independent cross-sectional entities.",
            }

        if abs(skew) >= 1.0 or has_outliers:
            return {
                "column": col,
                "detected_issue": f"Numerical missingness ({missing_pct:.1f}%) with skew ({skew:.2f}) or outliers",
                "recommended_technique": "median",
                "recommended_label": "Median Imputation",
                "statistical_reasoning": (
                    f"'{col}' exhibits skewness ({skew:.2f}) or extreme observations. Unlike the mean, "
                    "the median is robust to extreme values and preserves the typical center of the distribution."
                ),
                "alternative_techniques": ["KNN imputation", "Remove rows (if MCAR and <5% missing)"],
                "potential_disadvantages": "Reduces feature variance and ignores multivariate relationships with other features.",
                "inappropriate_conditions": "Avoid single-value median imputation when >30% of values are missing or strong feature correlations make KNN more accurate.",
            }

        if missing_pct >= 10.0 and len(df.select_dtypes(include=[np.number]).columns) >= 2:
            return {
                "column": col,
                "detected_issue": f"Moderate numerical missingness ({missing_pct:.1f}%) in roughly symmetric feature",
                "recommended_technique": "knn",
                "recommended_label": "KNN Imputation",
                "statistical_reasoning": (
                    f"With {missing_pct:.1f}% missingness and multiple numerical predictors available, "
                    "KNN imputation leverages multivariate similarity across rows to preserve relationships better than univariate mean/median."
                ),
                "alternative_techniques": ["Mean imputation", "Median imputation"],
                "potential_disadvantages": "Computationally heavier on large datasets and sensitive to feature scaling.",
                "inappropriate_conditions": "Inappropriate if numerical predictors are uncorrelated noise or features have vastly different unscaled ranges.",
            }

        return {
            "column": col,
            "detected_issue": f"Low-to-moderate numerical missingness ({missing_pct:.1f}%) in symmetric distribution",
            "recommended_technique": "mean",
            "recommended_label": "Mean Imputation",
            "statistical_reasoning": (
                f"'{col}' has low skewness ({skew:.2f}) without severe outliers, so the sample mean provides an unbiased central estimate."
            ),
            "alternative_techniques": ["Median imputation", "KNN imputation", "Remove rows"],
            "potential_disadvantages": "Slightly compresses variance and weakens correlation estimates.",
            "inappropriate_conditions": "Inappropriate if the distribution is strongly skewed or contains extreme outliers.",
        }

    # Categorical / boolean / datetime
    if has_temporal_order:
        return {
            "column": col,
            "detected_issue": f"Categorical/temporal missingness ({missing_pct:.1f}%) in ordered data",
            "recommended_technique": "ffill",
            "recommended_label": "Forward Fill",
            "statistical_reasoning": (
                "For sequential records, carrying the most recent valid category forward preserves state continuity."
            ),
            "alternative_techniques": ["Mode imputation", "Constant value ('Missing')"],
            "potential_disadvantages": "Propagates stale values if missingness spans long time periods.",
            "inappropriate_conditions": "Inappropriate for unordered cross-sectional records.",
        }

    if missing_pct < 5.0:
        return {
            "column": col,
            "detected_issue": f"Low categorical missingness ({missing_pct:.1f}%)",
            "recommended_technique": "mode",
            "recommended_label": "Mode Imputation",
            "statistical_reasoning": (
                f"Only {missing_pct:.1f}% of '{col}' is missing. Replacing gaps with the most frequent category retains sample size with minimal distortion."
            ),
            "alternative_techniques": ["Constant value ('Unknown')", "Remove selected rows"],
            "potential_disadvantages": "Artificially inflates the dominant category frequency.",
            "inappropriate_conditions": "Inappropriate if missingness is informative (should instead use an explicit 'Unknown' category).",
        }

    return {
        "column": col,
        "detected_issue": f"Substantial categorical missingness ({missing_pct:.1f}%)",
        "recommended_technique": "constant",
        "recommended_label": "Constant Value ('Unknown')",
        "statistical_reasoning": (
            f"Assigning an explicit 'Unknown' category preserves all {len(df)} records and avoids biasing the dominant class."
        ),
        "alternative_techniques": ["Mode imputation", "Remove rows"],
        "potential_disadvantages": "Adds an extra category level that must be handled by encoders.",
        "inappropriate_conditions": "Avoid if downstream domain logic strictly prohibits synthetic category labels.",
    }


def analyze_missing_values(df: pd.DataFrame, has_temporal_order: bool = False) -> Dict[str, Any]:
    """Compute column-wise missingness, heatmap matrix, incomplete records, and recommendations."""
    n_rows, n_cols = df.shape
    total_missing = int(df.isna().sum().sum())
    rows_with_missing_mask = df.isna().any(axis=1)
    rows_with_missing_count = int(rows_with_missing_mask.sum())

    col_summary: List[Dict[str, Any]] = []
    recommendations: List[Dict[str, Any]] = []

    for col in df.columns:
        m_cnt = int(df[col].isna().sum())
        m_pct = round((m_cnt / max(1, n_rows)) * 100, 2)
        col_kind = _classify_column_type(df[col])
        col_summary.append(
            {
                "column": col,
                "inferred_type": col_kind,
                "missing_count": m_cnt,
                "missing_pct": m_pct,
                "non_null_count": int(n_rows - m_cnt),
            }
        )
        if m_cnt > 0:
            recommendations.append(_recommend_missing_strategy(df, col, m_pct, has_temporal_order))

    col_summary.sort(key=lambda item: item["missing_count"], reverse=True)

    # Sampled heatmap matrix (prioritizing rows that have missing values, up to 80 rows)
    missing_indices = df.index[rows_with_missing_mask].tolist()
    complete_indices = df.index[~rows_with_missing_mask].tolist()
    sample_indices = (missing_indices[:60] + complete_indices[:20])[:80]
    sample_indices.sort()
    heatmap_df = df.loc[sample_indices] if sample_indices else df.head(40)
    heatmap_z = heatmap_df.isna().astype(int).values.tolist()
    heatmap_y = [f"Row {idx}" for idx in heatmap_df.index.tolist()]

    incomplete_records_df = df[rows_with_missing_mask].head(50).copy()
    incomplete_records_df.insert(0, "__row_index__", incomplete_records_df.index.tolist())

    return sanitize_for_json(
        {
            "summary": {
                "total_rows": int(n_rows),
                "total_columns": int(n_cols),
                "total_missing_cells": total_missing,
                "missing_cells_pct": round((total_missing / max(1, n_rows * n_cols)) * 100, 2),
                "rows_with_missing": rows_with_missing_count,
                "rows_with_missing_pct": round((rows_with_missing_count / max(1, n_rows)) * 100, 2),
                "columns_with_missing": sum(1 for c in col_summary if c["missing_count"] > 0),
            },
            "columns": col_summary,
            "heatmap": {
                "columns": list(df.columns),
                "row_labels": heatmap_y,
                "matrix": heatmap_z,
            },
            "incomplete_records": sanitize_dataframe_records(incomplete_records_df),
            "recommendations": recommendations,
        }
    )


def apply_missing_treatment(
    df: pd.DataFrame,
    strategy: str,
    columns: List[str],
    constant_value: Optional[Any] = None,
    n_neighbors: int = 5,
    interpolation_method: str = "linear",
) -> Tuple[pd.DataFrame, Dict[str, Any], str]:
    """Apply a missing-value treatment and return (new_df, comparison_summary, python_code)."""
    if not columns and strategy != "drop_rows":
        raise InvalidOperationError("Select at least one column for missing-value treatment.")

    target_cols = columns if columns else list(df.columns)
    missing_cols = [c for c in target_cols if c not in df.columns]
    if missing_cols:
        raise InvalidOperationError(f"Column(s) not found: {', '.join(missing_cols)}")

    out = df.copy()
    missing_before = {c: int(df[c].isna().sum()) for c in target_cols}
    rows_before = int(len(df))
    code_lines: List[str] = []

    if strategy == "drop_columns":
        out = out.drop(columns=target_cols)
        code_lines.append(f"df = df.drop(columns={target_cols!r})")
    elif strategy == "drop_rows":
        out = out.dropna(subset=target_cols).reset_index(drop=True)
        code_lines.append(f"df = df.dropna(subset={target_cols!r}).reset_index(drop=True)")
    elif strategy == "knn":
        non_numeric = [c for c in target_cols if not pd.api.types.is_numeric_dtype(out[c])]
        if non_numeric:
            raise InvalidOperationError(
                f"KNN imputation requires numerical columns. Non-numerical: {', '.join(non_numeric)}"
            )
        numeric_pool = list(out.select_dtypes(include=[np.number]).columns)
        # Drop all-NaN columns from KNN pool so KNNImputer won't drop dimensions unexpectedly
        valid_pool = [c for c in numeric_pool if out[c].notna().any()]
        for c in target_cols:
            if c not in valid_pool:
                raise InvalidOperationError(f"Column '{c}' has no non-null values to impute from.")
        k = max(1, min(int(n_neighbors), max(1, len(out) - 1)))
        imputer = KNNImputer(n_neighbors=k)
        imputed_arr = imputer.fit_transform(out[valid_pool])
        imputed_df = pd.DataFrame(imputed_arr, columns=valid_pool, index=out.index)
        for c in target_cols:
            out[c] = imputed_df[c]
        code_lines.append("from sklearn.impute import KNNImputer")
        code_lines.append(f"_knn_cols = {valid_pool!r}")
        code_lines.append(f"_imputer = KNNImputer(n_neighbors={k})")
        code_lines.append("_imputed = pd.DataFrame(_imputer.fit_transform(df[_knn_cols]), columns=_knn_cols, index=df.index)")
        for c in target_cols:
            code_lines.append(f"df[{safe_python_repr(c)}] = _imputed[{safe_python_repr(c)}]")
    else:
        for col in target_cols:
            col_repr = safe_python_repr(col)
            if strategy == "mean":
                if not pd.api.types.is_numeric_dtype(out[col]):
                    raise InvalidOperationError(f"Mean imputation requires a numerical column ('{col}' is {out[col].dtype}).")
                fill_val = out[col].mean()
                if pd.isna(fill_val):
                    raise InvalidOperationError(f"Column '{col}' has no non-null values to compute mean.")
                out[col] = out[col].fillna(fill_val)
                code_lines.append(f"df[{col_repr}] = df[{col_repr}].fillna(df[{col_repr}].mean())")
            elif strategy == "median":
                if not pd.api.types.is_numeric_dtype(out[col]):
                    raise InvalidOperationError(f"Median imputation requires a numerical column ('{col}' is {out[col].dtype}).")
                fill_val = out[col].median()
                if pd.isna(fill_val):
                    raise InvalidOperationError(f"Column '{col}' has no non-null values to compute median.")
                out[col] = out[col].fillna(fill_val)
                code_lines.append(f"df[{col_repr}] = df[{col_repr}].fillna(df[{col_repr}].median())")
            elif strategy == "mode":
                modes = out[col].mode(dropna=True)
                if modes.empty:
                    raise InvalidOperationError(f"Column '{col}' has no non-null values to compute mode.")
                fill_val = modes.iloc[0]
                out[col] = out[col].fillna(fill_val)
                code_lines.append(f"df[{col_repr}] = df[{col_repr}].fillna(df[{col_repr}].mode().iloc[0])")
            elif strategy == "constant":
                if constant_value is None or constant_value == "":
                    raise InvalidOperationError("Provide a constant fill value.")
                val = constant_value
                if pd.api.types.is_numeric_dtype(out[col]):
                    try:
                        val = float(constant_value)
                    except (TypeError, ValueError) as exc:
                        raise InvalidOperationError(
                            f"Constant value '{constant_value}' cannot be placed into numerical column '{col}'."
                        ) from exc
                out[col] = out[col].fillna(val)
                code_lines.append(f"df[{col_repr}] = df[{col_repr}].fillna({val!r})")
            elif strategy == "ffill":
                out[col] = out[col].ffill()
                code_lines.append(f"df[{col_repr}] = df[{col_repr}].ffill()")
            elif strategy == "bfill":
                out[col] = out[col].bfill()
                code_lines.append(f"df[{col_repr}] = df[{col_repr}].bfill()")
            elif strategy == "interpolate":
                if not pd.api.types.is_numeric_dtype(out[col]):
                    raise InvalidOperationError(f"Interpolation requires a numerical column ('{col}' is {out[col].dtype}).")
                out[col] = out[col].interpolate(method=interpolation_method, limit_direction="both")
                code_lines.append(
                    f"df[{col_repr}] = df[{col_repr}].interpolate(method={interpolation_method!r}, limit_direction='both')"
                )
            else:
                raise InvalidOperationError(f"Unsupported missing-value strategy '{strategy}'.")

    # Build before/after comparison
    col_comparisons = []
    affected_records = 0
    if strategy == "drop_rows":
        affected_records = rows_before - int(len(out))
    elif strategy == "drop_columns":
        affected_records = rows_before
    else:
        for col in target_cols:
            after_m = int(out[col].isna().sum())
            filled = missing_before[col] - after_m
            affected_records += max(0, filled)
            entry: Dict[str, Any] = {
                "column": col,
                "missing_before": missing_before[col],
                "missing_after": after_m,
                "values_filled": max(0, filled),
            }
            if pd.api.types.is_numeric_dtype(df[col]) and pd.api.types.is_numeric_dtype(out[col]):
                entry["mean_before"] = float(df[col].mean()) if df[col].notna().any() else None
                entry["mean_after"] = float(out[col].mean()) if out[col].notna().any() else None
                entry["std_before"] = float(df[col].std()) if df[col].notna().sum() > 1 else None
                entry["std_after"] = float(out[col].std()) if out[col].notna().sum() > 1 else None
            col_comparisons.append(entry)

    comparison = sanitize_for_json(
        {
            "strategy": strategy,
            "target_columns": target_cols,
            "rows_before": rows_before,
            "rows_after": int(len(out)),
            "columns_before": int(df.shape[1]),
            "columns_after": int(out.shape[1]),
            "total_missing_before": int(df.isna().sum().sum()),
            "total_missing_after": int(out.isna().sum().sum()),
            "affected_records": int(affected_records),
            "column_comparisons": col_comparisons,
            "preview_after": sanitize_dataframe_records(out.head(15)),
        }
    )

    return out, comparison, "\n".join(code_lines)
