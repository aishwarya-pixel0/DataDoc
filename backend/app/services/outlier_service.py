from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from app.core.exceptions import InvalidOperationError
from app.utils.serialization import safe_python_repr, sanitize_dataframe_records, sanitize_for_json


def detect_outliers(
    df: pd.DataFrame,
    column: Optional[str] = None,
    iqr_multiplier: float = 1.5,
    zscore_threshold: float = 3.0,
    contamination: float = 0.05,
    n_estimators: int = 100,
    random_state: int = 42,
    scatter_x_column: Optional[str] = None,
) -> Dict[str, Any]:
    """Run IQR, Z-score, and Isolation Forest outlier detection and cross-method comparison."""
    numeric_cols = list(df.select_dtypes(include=[np.number]).columns)
    if not numeric_cols:
        return sanitize_for_json(
            {
                "numeric_columns": [],
                "selected_column": None,
                "message": "No numerical columns are available for outlier detection.",
            }
        )

    target_col = column if column in numeric_cols else numeric_cols[0]
    series = pd.to_numeric(df[target_col], errors="coerce")
    valid_mask = series.notna() & np.isfinite(series)
    valid_series = series[valid_mask]
    n_valid = int(len(valid_series))

    if n_valid == 0:
        raise InvalidOperationError(f"Column '{target_col}' contains no valid numerical observations.")

    # 1. IQR Method
    q1 = float(valid_series.quantile(0.25))
    q3 = float(valid_series.quantile(0.75))
    iqr = q3 - q1
    iqr_lower = q1 - iqr_multiplier * iqr
    iqr_upper = q3 + iqr_multiplier * iqr
    iqr_mask = valid_mask & ((series < iqr_lower) | (series > iqr_upper))

    # 2. Z-score Method (safe when std == 0)
    mean_val = float(valid_series.mean())
    std_val = float(valid_series.std(ddof=1)) if n_valid > 1 else 0.0
    if std_val == 0.0:
        z_scores = pd.Series(0.0, index=df.index)
        z_mask = pd.Series(False, index=df.index)
    else:
        z_scores = (series - mean_val) / std_val
        z_mask = valid_mask & (z_scores.abs() > zscore_threshold)

    # 3. Isolation Forest (univariate on target_col + multivariate across numeric_cols)
    iso_mask = pd.Series(False, index=df.index)
    iso_scores = pd.Series(0.0, index=df.index)
    iso_features_used: List[str] = []

    valid_num_cols = [c for c in numeric_cols if df[c].notna().any()]
    if valid_num_cols and n_valid >= 5:
        iso_features_used = valid_num_cols
        iso_df = df[valid_num_cols].copy()
        for c in valid_num_cols:
            med = iso_df[c].median()
            iso_df[c] = iso_df[c].fillna(0.0 if pd.isna(med) else med)
        contam = max(0.005, min(0.45, float(contamination)))
        est = max(10, min(500, int(n_estimators)))
        clf = IsolationForest(
            contamination=contam,
            n_estimators=est,
            random_state=int(random_state),
        )
        preds = clf.fit_predict(iso_df)
        scores = clf.decision_function(iso_df)
        iso_mask = pd.Series(preds == -1, index=df.index)
        iso_scores = pd.Series(scores, index=df.index)

    # Comparison across methods
    iqr_set = set(df.index[iqr_mask].tolist())
    z_set = set(df.index[z_mask].tolist())
    iso_set = set(df.index[iso_mask].tolist())
    all_flagged = sorted(iqr_set | z_set | iso_set)

    affected_records: List[Dict[str, Any]] = []
    for idx in all_flagged[:100]:
        row_dict = sanitize_dataframe_records(df.loc[[idx]])[0]
        row_dict["__row_index__"] = int(idx)
        row_dict["__iqr_outlier__"] = idx in iqr_set
        row_dict["__zscore_outlier__"] = idx in z_set
        row_dict["__zscore__"] = round(float(z_scores.loc[idx]), 3) if pd.notna(z_scores.loc[idx]) else None
        row_dict["__iso_outlier__"] = idx in iso_set
        row_dict["__iso_score__"] = round(float(iso_scores.loc[idx]), 4)
        affected_records.append(row_dict)

    # Scatter plot payload (sampled if huge, always keeping outliers)
    x_col = scatter_x_column if scatter_x_column in numeric_cols and scatter_x_column != target_col else None
    sample_indices = list(valid_series.index)
    if len(sample_indices) > 1200:
        non_outliers = [i for i in sample_indices if i not in all_flagged]
        rng = np.random.default_rng(42)
        keep_n = max(100, 1200 - len(all_flagged))
        sampled_normal = rng.choice(non_outliers, size=min(keep_n, len(non_outliers)), replace=False).tolist()
        plot_indices = sorted(set(sampled_normal) | (set(all_flagged) & set(sample_indices)))
    else:
        plot_indices = sample_indices

    scatter_points = []
    for idx in plot_indices:
        x_val = float(df.loc[idx, x_col]) if x_col and pd.notna(df.loc[idx, x_col]) else int(idx)
        y_val = float(series.loc[idx])
        methods = []
        if idx in iqr_set:
            methods.append("IQR")
        if idx in z_set:
            methods.append("Z-Score")
        if idx in iso_set:
            methods.append("Isolation Forest")
        scatter_points.append(
            {
                "row_index": int(idx),
                "x": x_val,
                "y": y_val,
                "is_outlier": bool(methods),
                "methods": methods,
            }
        )

    # Histogram for distribution chart
    if valid_series.nunique() <= 1:
        hist_counts = [n_valid]
        v0 = float(valid_series.iloc[0])
        hist_edges = [v0 - 0.5, v0 + 0.5]
    else:
        bins = min(25, max(5, int(np.sqrt(n_valid))))
        hist_c, hist_e = np.histogram(valid_series.to_numpy(), bins=bins)
        hist_counts = hist_c.tolist()
        hist_edges = hist_e.tolist()

    return sanitize_for_json(
        {
            "numeric_columns": numeric_cols,
            "selected_column": target_col,
            "valid_count": n_valid,
            "iqr": {
                "multiplier": iqr_multiplier,
                "q1": q1,
                "q3": q3,
                "iqr": iqr,
                "lower_bound": iqr_lower,
                "upper_bound": iqr_upper,
                "outlier_count": len(iqr_set),
                "outlier_pct": round((len(iqr_set) / max(1, n_valid)) * 100, 2),
                "outlier_indices": sorted(iqr_set),
            },
            "zscore": {
                "threshold": zscore_threshold,
                "mean": mean_val,
                "std": std_val,
                "zero_std_warning": std_val == 0.0,
                "outlier_count": len(z_set),
                "outlier_pct": round((len(z_set) / max(1, n_valid)) * 100, 2),
                "outlier_indices": sorted(z_set),
            },
            "isolation_forest": {
                "contamination": contamination,
                "n_estimators": n_estimators,
                "random_state": random_state,
                "features_used": iso_features_used,
                "outlier_count": len(iso_set),
                "outlier_pct": round((len(iso_set) / max(1, len(df))) * 100, 2),
                "outlier_indices": sorted(iso_set),
            },
            "comparison": {
                "union_count": len(all_flagged),
                "all_three_agree_count": len(iqr_set & z_set & iso_set),
                "iqr_and_zscore_count": len(iqr_set & z_set),
                "iqr_and_iso_count": len(iqr_set & iso_set),
                "zscore_and_iso_count": len(z_set & iso_set),
            },
            "affected_records": affected_records,
            "charts": {
                "box_values": valid_series.iloc[:1500].tolist(),
                "histogram": {"counts": hist_counts, "edges": hist_edges},
                "scatter": {
                    "x_label": x_col or "Row Index",
                    "y_label": target_col,
                    "points": scatter_points,
                },
            },
            "explanation": (
                "An outlier is an observation that deviates markedly from the bulk of the data. "
                "It does NOT automatically mean an error: extreme values can reflect genuine high-value events "
                "(such as VIP income or rare sensor spikes). Always inspect domain plausibility before removing or capping."
            ),
        }
    )


def apply_outlier_treatment(
    df: pd.DataFrame,
    column: str,
    action: str,
    row_indices: Optional[List[int]] = None,
    lower_bound: Optional[float] = None,
    upper_bound: Optional[float] = None,
    transform_method: str = "log1p",
) -> Tuple[pd.DataFrame, Dict[str, Any], str]:
    """Treat outliers by removing selected rows, capping/winsorizing, or transforming."""
    if column not in df.columns:
        raise InvalidOperationError(f"Column '{column}' not found.")
    if not pd.api.types.is_numeric_dtype(df[column]):
        raise InvalidOperationError(f"Column '{column}' must be numerical.")

    out = df.copy()
    col_repr = safe_python_repr(column)
    rows_before = int(len(df))

    if action == "remove":
        indices = sorted({int(i) for i in (row_indices or []) if 0 <= int(i) < rows_before})
        if not indices:
            raise InvalidOperationError("No valid outlier row indices were provided for removal.")
        out = out.drop(index=indices).reset_index(drop=True)
        affected = len(indices)
        code = f"df = df.drop(index={indices!r}).reset_index(drop=True)"
    elif action == "cap":
        q1 = float(out[column].quantile(0.25))
        q3 = float(out[column].quantile(0.75))
        iqr = q3 - q1
        lb = float(lower_bound) if lower_bound is not None else (q1 - 1.5 * iqr)
        ub = float(upper_bound) if upper_bound is not None else (q3 + 1.5 * iqr)
        if lb > ub:
            raise InvalidOperationError("Lower bound cannot exceed upper bound.")
        affected = int(((out[column] < lb) | (out[column] > ub)).sum())
        out[column] = out[column].clip(lower=lb, upper=ub)
        code = f"df[{col_repr}] = df[{col_repr}].clip(lower={lb:.6g}, upper={ub:.6g})"
    elif action == "transform":
        series = out[column]
        min_v = float(series.min()) if series.notna().any() else 0.0
        if transform_method == "log1p":
            if min_v <= -1:
                raise InvalidOperationError(
                    f"Cannot apply log1p to '{column}' because minimum value is {min_v:.4g} (must be > -1)."
                )
            out[column] = np.log1p(series)
            code = f"import numpy as np\ndf[{col_repr}] = np.log1p(df[{col_repr}])"
        elif transform_method == "sqrt":
            if min_v < 0:
                raise InvalidOperationError(
                    f"Cannot apply sqrt to '{column}' because minimum value is {min_v:.4g} (must be >= 0)."
                )
            out[column] = np.sqrt(series)
            code = f"import numpy as np\ndf[{col_repr}] = np.sqrt(df[{col_repr}])"
        else:
            raise InvalidOperationError(f"Unsupported transform method '{transform_method}'.")
        affected = int(series.notna().sum())
    else:
        raise InvalidOperationError(f"Unsupported outlier action '{action}'.")

    impact = sanitize_for_json(
        {
            "action": action,
            "column": column,
            "rows_before": rows_before,
            "rows_after": int(len(out)),
            "affected_records": affected,
            "mean_before": float(df[column].mean()) if df[column].notna().any() else None,
            "mean_after": float(out[column].mean()) if column in out.columns and out[column].notna().any() else None,
            "std_before": float(df[column].std()) if df[column].notna().sum() > 1 else None,
            "std_after": float(out[column].std()) if column in out.columns and out[column].notna().sum() > 1 else None,
            "preview_after": sanitize_dataframe_records(out.head(15)),
        }
    )
    return out, impact, code
