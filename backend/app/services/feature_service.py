from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.services.profiling_service import profile_dataset
from app.utils.serialization import sanitize_for_json


def _correlation_ratio(categories: pd.Series, values: pd.Series) -> float:
    """Compute correlation ratio (eta) between a categorical series and a numerical series."""
    valid = pd.DataFrame({"cat": categories, "val": values}).dropna()
    if len(valid) < 3 or valid["cat"].nunique() < 2:
        return 0.0
    grand_mean = valid["val"].mean()
    total_ss = ((valid["val"] - grand_mean) ** 2).sum()
    if total_ss == 0:
        return 0.0
    between_ss = sum(
        len(grp) * ((grp["val"].mean() - grand_mean) ** 2)
        for _, grp in valid.groupby("cat")
    )
    return float(np.sqrt(max(0.0, min(1.0, between_ss / total_ss))))


def _cramers_v(x: pd.Series, y: pd.Series) -> float:
    """Compute bias-corrected Cramér's V association between two categorical columns."""
    valid = pd.DataFrame({"x": x.astype(str), "y": y.astype(str)}).dropna()
    if len(valid) < 4 or valid["x"].nunique() < 2 or valid["y"].nunique() < 2:
        return 0.0
    ct = pd.crosstab(valid["x"], valid["y"])
    n = ct.sum().sum()
    row_sums = ct.sum(axis=1).to_numpy()[:, None]
    col_sums = ct.sum(axis=0).to_numpy()[None, :]
    expected = (row_sums * col_sums) / max(1, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        chi2 = np.nansum(((ct.to_numpy() - expected) ** 2) / np.where(expected > 0, expected, 1))
    r, k = ct.shape
    denom = max(1, min(k - 1, r - 1))
    return float(np.sqrt(max(0.0, min(1.0, (chi2 / max(1, n)) / denom))))


def analyze_features(
    df: pd.DataFrame,
    correlation_threshold: float = 0.75,
    multicollinearity_threshold: float = 0.85,
    target_column: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute correlation matrices, multicollinearity alerts, feature flags, and target relationships."""
    profile = profile_dataset(df)
    col_profiles = profile["columns"]
    n_rows = max(1, len(df))

    num_cols = [c for c in df.select_dtypes(include=[np.number]).columns if df[c].nunique(dropna=True) > 1]

    pearson_matrix: List[List[Optional[float]]] = []
    spearman_matrix: List[List[Optional[float]]] = []
    strong_positive: List[Dict[str, Any]] = []
    strong_negative: List[Dict[str, Any]] = []
    multicollinearity_warnings: List[Dict[str, Any]] = []
    redundant_features: List[Dict[str, Any]] = []

    if len(num_cols) >= 2:
        p_df = df[num_cols].corr(method="pearson")
        s_df = df[num_cols].corr(method="spearman")
        pearson_matrix = p_df.values.tolist()
        spearman_matrix = s_df.values.tolist()

        for i in range(len(num_cols)):
            for j in range(i + 1, len(num_cols)):
                c1, c2 = num_cols[i], num_cols[j]
                p_val = p_df.iloc[i, j]
                s_val = s_df.iloc[i, j]
                if pd.isna(p_val):
                    continue
                p_f = float(p_val)
                s_f = float(s_val) if pd.notna(s_val) else 0.0

                pair_info = {
                    "feature_a": c1,
                    "feature_b": c2,
                    "pearson": round(p_f, 4),
                    "spearman": round(s_f, 4),
                }
                if p_f >= correlation_threshold:
                    strong_positive.append(pair_info)
                elif p_f <= -correlation_threshold:
                    strong_negative.append(pair_info)

                if abs(p_f) >= multicollinearity_threshold:
                    multicollinearity_warnings.append(
                        {
                            **pair_info,
                            "severity": "high" if abs(p_f) >= 0.93 else "medium",
                            "message": (
                                f"'{c1}' and '{c2}' share |r| = {abs(p_f):.3f}, indicating potential multicollinearity "
                                "which can destabilize linear model coefficients."
                            ),
                        }
                    )
                if abs(p_f) >= 0.95:
                    redundant_features.append(
                        {
                            **pair_info,
                            "message": f"'{c1}' and '{c2}' are near-collinear (|r| = {abs(p_f):.3f}); one may be redundant.",
                        }
                    )

    # Feature characteristics
    constant_features: List[str] = []
    near_constant_features: List[Dict[str, Any]] = []
    high_cardinality_features: List[Dict[str, Any]] = []
    potential_id_features: List[str] = []
    highly_skewed_features: List[Dict[str, Any]] = []
    mixed_type_features: List[Dict[str, Any]] = []

    for cp in col_profiles:
        col = cp["column"]
        if cp["is_constant"] or cp["is_empty"]:
            constant_features.append(col)
        else:
            vc = df[col].dropna().value_counts(normalize=True)
            if not vc.empty and float(vc.iloc[0]) >= 0.95:
                near_constant_features.append(
                    {
                        "column": col,
                        "dominant_value": str(vc.index[0]),
                        "dominant_pct": round(float(vc.iloc[0]) * 100, 2),
                    }
                )

        if cp["inferred_type"] == "categorical":
            u_cnt = cp["unique_count"]
            if u_cnt > 25 or (cp["non_null_count"] >= 20 and (u_cnt / cp["non_null_count"]) >= 0.5):
                high_cardinality_features.append(
                    {
                        "column": col,
                        "unique_count": u_cnt,
                        "cardinality_ratio": round(u_cnt / max(1, cp["non_null_count"]), 3),
                    }
                )

        if cp["is_potential_id"]:
            potential_id_features.append(col)

        num_stats = cp.get("numerical_stats")
        if num_stats and abs(num_stats["skewness"]) >= 1.0:
            highly_skewed_features.append(
                {
                    "column": col,
                    "skewness": round(num_stats["skewness"], 3),
                    "direction": "right-skewed" if num_stats["skewness"] > 0 else "left-skewed",
                }
            )

        mixed = cp.get("mixed_types", {})
        if mixed.get("is_mixed"):
            mixed_type_features.append(
                {
                    "column": col,
                    "detected_types": mixed.get("detected_types", []),
                    "invalid_numeric_count": mixed.get("invalid_numeric_count", 0),
                }
            )

    # Target variable relationships + target leakage warnings
    target_relationships: List[Dict[str, Any]] = []
    target_leakage_warnings: List[Dict[str, Any]] = []
    target_kind: Optional[str] = None

    if target_column and target_column in df.columns:
        target_series = df[target_column]
        target_is_num = pd.api.types.is_numeric_dtype(target_series) and target_series.nunique(dropna=True) > 10
        target_kind = "numerical" if target_is_num else "categorical"

        for col in df.columns:
            if col == target_column:
                continue
            feat = df[col]
            feat_is_num = pd.api.types.is_numeric_dtype(feat)
            score = 0.0
            metric_name = ""

            if target_is_num and feat_is_num:
                valid = df[[col, target_column]].dropna()
                if len(valid) >= 3 and valid[col].std() > 0 and valid[target_column].std() > 0:
                    score = float(valid[col].corr(valid[target_column]))
                metric_name = "Pearson r"
            elif target_is_num and not feat_is_num:
                score = _correlation_ratio(feat, target_series)
                metric_name = "Correlation Ratio (eta)"
            elif not target_is_num and feat_is_num:
                score = _correlation_ratio(target_series, feat)
                metric_name = "Correlation Ratio (eta)"
            else:
                score = _cramers_v(feat, target_series)
                metric_name = "Cramér's V"

            abs_score = abs(score)
            target_relationships.append(
                {
                    "feature": col,
                    "metric": metric_name,
                    "value": round(score, 4),
                    "abs_value": round(abs_score, 4),
                }
            )

            if abs_score >= 0.92 and col not in potential_id_features:
                target_leakage_warnings.append(
                    {
                        "feature": col,
                        "metric": metric_name,
                        "score": round(score, 4),
                        "warning": (
                            f"Potential target leakage indicator: '{col}' has an unusually strong statistical "
                            f"association ({metric_name} = {score:.3f}) with '{target_column}'. "
                            "Investigate domain timing—this feature may only exist after the target outcome is known, "
                            "or it could simply be a legitimately strong predictor."
                        ),
                    }
                )

        target_relationships.sort(key=lambda item: item["abs_value"], reverse=True)

    return sanitize_for_json(
        {
            "correlation": {
                "columns": num_cols,
                "pearson_matrix": pearson_matrix,
                "spearman_matrix": spearman_matrix,
                "threshold": correlation_threshold,
                "multicollinearity_threshold": multicollinearity_threshold,
                "strong_positive": sorted(strong_positive, key=lambda x: -x["pearson"]),
                "strong_negative": sorted(strong_negative, key=lambda x: x["pearson"]),
                "multicollinearity_warnings": multicollinearity_warnings,
            },
            "characteristics": {
                "constant_features": constant_features,
                "near_constant_features": near_constant_features,
                "high_cardinality_features": high_cardinality_features,
                "potential_identifier_columns": potential_id_features,
                "redundant_features": redundant_features,
                "highly_skewed_features": highly_skewed_features,
                "mixed_type_features": mixed_type_features,
                "target_leakage_warnings": target_leakage_warnings,
            },
            "target_analysis": {
                "target_column": target_column if target_column in df.columns else None,
                "target_kind": target_kind,
                "relationships": target_relationships,
            },
        }
    )
