from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

import numpy as np
import pandas as pd

from app.services.feature_service import analyze_features
from app.services.profiling_service import profile_dataset
from app.utils.serialization import sanitize_for_json


DEFAULT_THRESHOLDS: Dict[str, float] = {
    "skew_threshold": 1.0,
    "correlation_threshold": 0.85,
    "high_cardinality_threshold": 20,
    "imbalance_ratio_threshold": 2.5,
    "missing_drop_threshold": 60.0,
    "near_constant_threshold": 0.95,
}


def generate_recommendations(
    df: pd.DataFrame,
    target_column: Optional[str] = None,
    thresholds: Optional[Dict[str, float]] = None,
    dismissed_ids: Optional[Set[str]] = None,
    applied_ids: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """
    Dynamically generate explainable, evidence-backed preprocessing recommendations
    from statistical profiling, feature analysis, and optional target imbalance checks.
    """
    cfg = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    dismissed = dismissed_ids or set()
    applied = applied_ids or set()

    profile = profile_dataset(df)
    summary = profile["summary"]
    col_profiles = profile["columns"]
    feat_analysis = analyze_features(
        df,
        correlation_threshold=min(0.75, cfg["correlation_threshold"]),
        multicollinearity_threshold=cfg["correlation_threshold"],
        target_column=target_column,
    )

    recs: List[Dict[str, Any]] = []

    def add_rec(
        rec_id: str,
        category: str,
        severity: str,
        affected_columns: List[str],
        evidence: str,
        recommended_action: str,
        explanation: str,
        alternative_actions: List[str],
        limitations: str,
        action_spec: Optional[Dict[str, Any]] = None,
    ) -> None:
        status = (
            "applied"
            if rec_id in applied
            else "dismissed"
            if rec_id in dismissed
            else "active"
        )
        recs.append(
            {
                "id": rec_id,
                "category": category,
                "severity": severity,
                "affected_columns": affected_columns,
                "affected_column": affected_columns[0] if affected_columns else None,
                "evidence": evidence,
                "recommended_action": recommended_action,
                "explanation": explanation,
                "alternative_actions": alternative_actions,
                "limitations": limitations,
                "action_spec": action_spec,
                "status": status,
            }
        )

    # 1. Exact duplicate rows
    dup_cnt = summary["duplicate_rows"]
    if dup_cnt > 0:
        dup_pct = summary["duplicate_rows_pct"]
        add_rec(
            rec_id="rec_duplicates_exact",
            category="duplicates",
            severity="high" if dup_pct >= 10 else "medium",
            affected_columns=[],
            evidence=f"Found {dup_cnt} exact duplicate row(s) ({dup_pct}% of {summary['row_count']} rows).",
            recommended_action="Inspect duplicate groups and remove redundant copies (keep first occurrence)",
            explanation=(
                "Duplicate records distort summary statistics, inflate effective sample size, and can leak "
                "between train and test splits if identical rows appear in both sets."
            ),
            alternative_actions=[
                "Keep last occurrence",
                "Retain all rows if duplicates represent legitimate repeated observations",
            ],
            limitations="Do not remove duplicates blindly if your domain tracks repeated transactions or longitudinal measurements.",
            action_spec={"module": "duplicates", "action": "keep_first"},
        )

    # 2. Constant & empty columns
    for col_p in col_profiles:
        col = col_p["column"]
        if col == target_column:
            continue
        if col_p["is_empty"]:
            add_rec(
                rec_id=f"rec_drop_empty_{col}",
                category="feature_selection",
                severity="high",
                affected_columns=[col],
                evidence=f"Column '{col}' has 100% missing values (0 non-null observations).",
                recommended_action=f"Remove empty column '{col}'",
                explanation="A completely empty column carries zero information and breaks many ML estimators.",
                alternative_actions=["Investigate upstream data extraction pipeline for missing join"],
                limitations="Removing the column discards its schema slot if downstream systems expect it.",
                action_spec={
                    "module": "preprocessing",
                    "operation": "remove_columns",
                    "columns": [col],
                },
            )
        elif col_p["is_constant"]:
            add_rec(
                rec_id=f"rec_drop_constant_{col}",
                category="feature_selection",
                severity="medium",
                affected_columns=[col],
                evidence=f"Column '{col}' has 1 unique non-null value across {col_p['non_null_count']} rows (zero variance).",
                recommended_action=f"Examine constant column '{col}' for removal",
                explanation="Zero-variance features provide no discriminative signal for classification or regression.",
                alternative_actions=["Retain only for audit/metadata tracking outside model training"],
                limitations="A column that is constant in one sample batch might vary in future production batches.",
                action_spec={
                    "module": "preprocessing",
                    "operation": "remove_columns",
                    "columns": [col],
                },
            )

    # 3. Identifier columns
    for id_col in summary["potential_identifier_columns"]:
        if id_col == target_column:
            continue
        add_rec(
            rec_id=f"rec_id_col_{id_col}",
            category="feature_selection",
            severity="medium",
            affected_columns=[id_col],
            evidence=f"'{id_col}' has high uniqueness and matches identifier naming/structure.",
            recommended_action=f"Exclude identifier column '{id_col}' from ML model features",
            explanation=(
                "Identifier columns cause tree and linear models to memorize row IDs rather than learning "
                "generalizable patterns, hurting test-set performance."
            ),
            alternative_actions=["Keep solely as a row key during data joining, then drop before modeling"],
            limitations="Verify that the column is truly an arbitrary ID rather than an informative ordinal code.",
            action_spec={
                "module": "preprocessing",
                "operation": "remove_columns",
                "columns": [id_col],
            },
        )

    # 4. Missing value recommendations
    for col_p in col_profiles:
        col = col_p["column"]
        m_cnt = col_p["missing_count"]
        m_pct = col_p["missing_pct"]
        if m_cnt == 0 or col_p["is_empty"]:
            continue

        if m_pct >= cfg["missing_drop_threshold"]:
            add_rec(
                rec_id=f"rec_missing_dropcol_{col}",
                category="missing_values",
                severity="high",
                affected_columns=[col],
                evidence=f"'{col}' is missing {m_cnt} values ({m_pct}% >= {cfg['missing_drop_threshold']}% threshold).",
                recommended_action=f"Consider dropping '{col}' or adding a missingness indicator",
                explanation="Imputing more than 60% of a feature relies heavily on synthetic assumptions.",
                alternative_actions=["Constant 'Unknown' imputation", "KNN imputation if strong covariates exist"],
                limitations="Dropping removes potentially predictive non-null values if missingness is informative.",
                action_spec={"module": "missing", "strategy": "drop_columns", "columns": [col]},
            )
        elif col_p["inferred_type"] == "numerical" and col_p.get("numerical_stats"):
            ns = col_p["numerical_stats"]
            skew = ns["skewness"]
            if abs(skew) >= cfg["skew_threshold"]:
                add_rec(
                    rec_id=f"rec_missing_median_{col}",
                    category="missing_values",
                    severity="high" if m_pct >= 15 else "medium",
                    affected_columns=[col],
                    evidence=f"'{col}' has {m_cnt} missing values ({m_pct}%) and skewness = {skew:.2f} (|skew| >= {cfg['skew_threshold']}).",
                    recommended_action=f"Investigate median imputation for '{col}'",
                    explanation=(
                        "Because the distribution is skewed, the mean is pulled toward the tail while the median "
                        "remains representative of a typical observation."
                    ),
                    alternative_actions=["KNN imputation", "Drop rows with missing values"],
                    limitations="Univariate median imputation reduces feature variance and ignores correlations with other columns.",
                    action_spec={"module": "missing", "strategy": "median", "columns": [col]},
                )
            else:
                add_rec(
                    rec_id=f"rec_missing_mean_{col}",
                    category="missing_values",
                    severity="medium" if m_pct >= 10 else "low",
                    affected_columns=[col],
                    evidence=f"'{col}' has {m_cnt} missing values ({m_pct}%) with approximately symmetric distribution (skew = {skew:.2f}).",
                    recommended_action=f"Apply mean imputation (or KNN) to '{col}'",
                    explanation="With low skewness, sample mean imputation preserves the distribution center without major tail bias.",
                    alternative_actions=["Median imputation", "KNN imputation"],
                    limitations="Slightly shrinks standard deviation and assumes Missing Completely At Random (MCAR).",
                    action_spec={"module": "missing", "strategy": "mean", "columns": [col]},
                )
        else:
            add_rec(
                rec_id=f"rec_missing_mode_{col}",
                category="missing_values",
                severity="medium" if m_pct >= 10 else "low",
                affected_columns=[col],
                evidence=f"Categorical/text column '{col}' has {m_cnt} missing values ({m_pct}%).",
                recommended_action=f"Impute '{col}' with mode or explicit 'Unknown' label",
                explanation="Mode imputation preserves sample size for low missingness; 'Unknown' preserves informative missingness.",
                alternative_actions=["Constant value ('Unknown')", "Drop incomplete rows"],
                limitations="Mode imputation inflates the most frequent category.",
                action_spec={"module": "missing", "strategy": "mode", "columns": [col]},
            )

    # 5. Consistency: inconsistent categories & mixed types
    for col_p in col_profiles:
        col = col_p["column"]
        mixed = col_p.get("mixed_types", {})
        if mixed.get("is_mixed"):
            add_rec(
                rec_id=f"rec_mixed_type_{col}",
                category="type_conversion",
                severity="high",
                affected_columns=[col],
                evidence=f"'{col}' mixes numeric and text entries ({mixed.get('invalid_numeric_count', 0)} non-numeric values).",
                recommended_action=f"Clean non-numeric strings and convert '{col}' to numeric",
                explanation="Mixed object columns force models to treat numbers as categorical labels or crash numeric pipelines.",
                alternative_actions=["Inspect invalid strings and replace before conversion"],
                limitations="Coercing unparseable strings converts them into NaN, which must then be handled.",
                action_spec={
                    "module": "preprocessing",
                    "operation": "to_numeric",
                    "columns": [col],
                },
            )

        cat_stats = col_p.get("categorical_stats")
        if cat_stats and cat_stats.get("inconsistent_categories"):
            groups = cat_stats["inconsistent_categories"]
            sample_vars = ", ".join(groups[0]["variants"][:3])
            add_rec(
                rec_id=f"rec_normalize_cat_{col}",
                category="consistency",
                severity="medium",
                affected_columns=[col],
                evidence=f"'{col}' has {len(groups)} category group(s) differing only in casing/whitespace (e.g. {sample_vars}).",
                recommended_action=f"Normalize whitespace and casing in '{col}'",
                explanation="Inconsistent labels split a single real-world category across multiple columns during encoding.",
                alternative_actions=["Manually map category synonyms via Replace Categories"],
                limitations="Automatic title/lowercase normalization may merge distinct acronyms if case carries meaning.",
                action_spec={
                    "module": "preprocessing",
                    "operation": "normalize_categories",
                    "columns": [col],
                    "params": {"case": "title"},
                },
            )

    # 6. Outliers / skewness -> RobustScaler or Log transform
    for col_p in col_profiles:
        col = col_p["column"]
        if col == target_column or col in summary["potential_identifier_columns"]:
            continue
        ns = col_p.get("numerical_stats")
        if not ns:
            continue
        iqr = ns["iqr"]
        if iqr > 0:
            lower = ns["q1"] - 1.5 * iqr
            upper = ns["q3"] + 1.5 * iqr
            s = pd.to_numeric(df[col], errors="coerce").dropna()
            outlier_cnt = int(((s < lower) | (s > upper)).sum())
            if outlier_cnt > 0:
                out_pct = round((outlier_cnt / max(1, len(s))) * 100, 2)
                add_rec(
                    rec_id=f"rec_robust_scale_{col}",
                    category="scaling",
                    severity="medium" if out_pct >= 3 else "low",
                    affected_columns=[col],
                    evidence=f"'{col}' contains {outlier_cnt} IQR-flagged extreme observation(s) ({out_pct}%) outside [{lower:.2f}, {upper:.2f}].",
                    recommended_action=f"Consider RobustScaler (or winsorization) for '{col}'",
                    explanation=(
                        "StandardScaler and MinMaxScaler are sensitive to extreme values. RobustScaler centers using the median "
                        "and scales by the IQR, limiting distortion from extreme observations."
                    ),
                    alternative_actions=["Log1p transform (if positive & right-skewed)", "Winsorize/clip extreme bounds"],
                    limitations="Tree-based models (Random Forest, Decision Tree) are scale-invariant and do not require scaling.",
                    action_spec={
                        "module": "preprocessing",
                        "operation": "robust_scaler",
                        "columns": [col],
                    },
                )

    # 7. Categorical encoding recommendations
    for col_p in col_profiles:
        col = col_p["column"]
        if col == target_column or col in summary["potential_identifier_columns"]:
            continue
        if col_p["inferred_type"] == "categorical" and not col_p["is_constant"]:
            u_cnt = col_p["unique_count"]
            if 2 <= u_cnt <= 10:
                add_rec(
                    rec_id=f"rec_onehot_{col}",
                    category="encoding",
                    severity="low",
                    affected_columns=[col],
                    evidence=f"Nominal feature '{col}' has low cardinality ({u_cnt} unique categories).",
                    recommended_action=f"Investigate One-Hot Encoding for '{col}'",
                    explanation="Low-cardinality nominal features encode cleanly into binary indicator columns without imposing false ordinal order.",
                    alternative_actions=["Ordinal Encoding (only if categories have an intrinsic order)", "Native categorical handling inside ML Playground"],
                    limitations="Remember to fit encoders inside the ML pipeline on training data only when evaluating models.",
                    action_spec={
                        "module": "preprocessing",
                        "operation": "one_hot_encode",
                        "columns": [col],
                    },
                )
            elif u_cnt > cfg["high_cardinality_threshold"]:
                add_rec(
                    rec_id=f"rec_rare_cat_{col}",
                    category="encoding",
                    severity="medium",
                    affected_columns=[col],
                    evidence=f"'{col}' has high cardinality ({u_cnt} unique categories).",
                    recommended_action=f"Group rare categories in '{col}' before encoding",
                    explanation="One-hot encoding high-cardinality columns creates sparse, high-dimensional matrices prone to overfitting.",
                    alternative_actions=["Drop if identifier-like", "Target/frequency encoding inside cross-validation"],
                    limitations="Grouping rare levels into 'Other' can merge distinct minority signals.",
                    action_spec={
                        "module": "preprocessing",
                        "operation": "rare_category_group",
                        "columns": [col],
                        "params": {"min_freq": 0.03},
                    },
                )

    # 8. Multicollinearity / Redundant features
    for warn in feat_analysis["correlation"]["multicollinearity_warnings"]:
        c1, c2 = warn["feature_a"], warn["feature_b"]
        if c1 == target_column or c2 == target_column:
            continue
        add_rec(
            rec_id=f"rec_collinear_{c1}_{c2}",
            category="feature_selection",
            severity=warn["severity"],
            affected_columns=[c1, c2],
            evidence=f"Pearson correlation between '{c1}' and '{c2}' is r = {warn['pearson']:.3f}.",
            recommended_action=f"Review correlated pair '{c1}' and '{c2}' for redundancy",
            explanation=(
                "Highly collinear features inflate coefficient variance in linear/logistic regression and split feature importance "
                "across redundant predictors."
            ),
            alternative_actions=["Use Ridge regularization", "Keep the more domain-interpretable feature and drop the other"],
            limitations="Collinearity generally does not hurt predictive accuracy of regularized or tree models, only coefficient interpretability.",
            action_spec={
                "module": "preprocessing",
                "operation": "remove_columns",
                "columns": [c2],
            },
        )

    # 9. Class imbalance recommendation when target_column is provided and categorical
    if target_column and target_column in df.columns:
        t_series = df[target_column].dropna()
        if not pd.api.types.is_numeric_dtype(t_series) or t_series.nunique() <= 10:
            vc = t_series.value_counts()
            if len(vc) >= 2:
                ratio = float(vc.iloc[0] / max(1, vc.iloc[-1]))
                if ratio >= cfg["imbalance_ratio_threshold"]:
                    maj_cls, maj_cnt = str(vc.index[0]), int(vc.iloc[0])
                    min_cls, min_cnt = str(vc.index[-1]), int(vc.iloc[-1])
                    add_rec(
                        rec_id=f"rec_imbalance_{target_column}",
                        category="class_imbalance",
                        severity="high" if ratio >= 4.0 else "medium",
                        affected_columns=[target_column],
                        evidence=(
                            f"Target '{target_column}' has imbalance ratio {ratio:.2f}:1 "
                            f"(majority '{maj_cls}': {maj_cnt}, minority '{min_cls}': {min_cnt})."
                        ),
                        recommended_action="Investigate class weighting or training-only SMOTE resampling in ML Playground",
                        explanation=(
                            "Severe class imbalance biases standard classifiers toward predicting the majority class, yielding misleadingly high accuracy "
                            "but poor minority-class recall and F1-score."
                        ),
                        alternative_actions=["Class weighting (class_weight='balanced')", "Random oversampling", "Random undersampling"],
                        limitations="Resampling must ONLY be applied to the training fold/split—never to validation or test data.",
                        action_spec={"module": "class_imbalance", "target_column": target_column},
                    )

    sev_rank = {"high": 0, "medium": 1, "low": 2}
    recs.sort(key=lambda r: (0 if r["status"] == "active" else 1, sev_rank.get(r["severity"], 3), r["category"]))

    return sanitize_for_json(
        {
            "total": len(recs),
            "active_count": sum(1 for r in recs if r["status"] == "active"),
            "dismissed_count": sum(1 for r in recs if r["status"] == "dismissed"),
            "applied_count": sum(1 for r in recs if r["status"] == "applied"),
            "thresholds": cfg,
            "recommendations": recs,
        }
    )
