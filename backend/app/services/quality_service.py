from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.services.profiling_service import profile_dataset
from app.utils.serialization import sanitize_for_json

DEFAULT_WEIGHTS = {
    "completeness": 0.30,
    "uniqueness": 0.25,
    "consistency": 0.25,
    "validity": 0.20,
}


def evaluate_data_quality(
    df: pd.DataFrame,
    validation_rules: Optional[List[Dict[str, Any]]] = None,
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Evaluate dataset quality across Completeness, Uniqueness, Consistency, and Validity.

    Produces a transparent, heuristic 0-100 indicator normalized across evaluated dimensions.
    Statistical outliers are intentionally NOT penalized here because extreme values can be valid.
    """
    rules = validation_rules or []
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    # Ensure non-negative weights
    w = {k: max(0.0, float(v)) for k, v in w.items()}

    profile = profile_dataset(df)
    summary = profile["summary"]
    col_profiles = profile["columns"]
    n_rows = max(1, summary["row_count"])
    n_cols = max(1, summary["column_count"])
    total_cells = max(1, n_rows * n_cols)

    issues: List[Dict[str, Any]] = []

    # 1. Completeness
    missing_cells = summary["missing_values_total"]
    completeness_score = round(100.0 * (1.0 - (missing_cells / total_cells)), 2)
    for col_p in col_profiles:
        m_cnt = col_p["missing_count"]
        m_pct = col_p["missing_pct"]
        if m_cnt > 0:
            sev = "high" if m_pct >= 25 else ("medium" if m_pct >= 5 else "low")
            issues.append(
                {
                    "id": f"comp_{col_p['column']}",
                    "dimension": "Completeness",
                    "severity": sev,
                    "column": col_p["column"],
                    "affected_records": m_cnt,
                    "description": f"Column '{col_p['column']}' has {m_cnt} missing values ({m_pct}%).",
                    "recommended_action": "Inspect missingness mechanism and apply targeted imputation or removal in Missing Values.",
                }
            )

    # 2. Uniqueness (exact duplicates + any user-defined unique_identifier rules)
    dup_rows = summary["duplicate_rows"]
    uniqueness_score = round(100.0 * (1.0 - (dup_rows / n_rows)), 2)
    if dup_rows > 0:
        dup_pct = summary["duplicate_rows_pct"]
        sev = "high" if dup_pct >= 15 else ("medium" if dup_pct >= 3 else "low")
        issues.append(
            {
                "id": "uniq_exact_duplicates",
                "dimension": "Uniqueness",
                "severity": sev,
                "column": None,
                "affected_records": dup_rows,
                "description": (
                    f"Detected {dup_rows} exact duplicate row(s) ({dup_pct}%). "
                    "Verify whether these represent data entry duplicates or legitimate repeated measurements."
                ),
                "recommended_action": "Review duplicate groups in Duplicate Records before deciding to keep or remove.",
            }
        )

    # 3. Consistency (inconsistent categories, mixed data types, constant/empty columns)
    consistency_penalties = 0.0
    for col_p in col_profiles:
        col_name = col_p["column"]
        if col_p["is_empty"]:
            consistency_penalties += 1.0 / n_cols
            issues.append(
                {
                    "id": f"cons_empty_{col_name}",
                    "dimension": "Consistency",
                    "severity": "high",
                    "column": col_name,
                    "affected_records": n_rows,
                    "description": f"Column '{col_name}' is completely empty (100% missing).",
                    "recommended_action": "Consider removing this empty column.",
                }
            )
        elif col_p["is_constant"]:
            consistency_penalties += 0.5 / n_cols
            issues.append(
                {
                    "id": f"cons_const_{col_name}",
                    "dimension": "Consistency",
                    "severity": "medium",
                    "column": col_name,
                    "affected_records": n_rows,
                    "description": f"Column '{col_name}' contains a single constant value across all non-null rows.",
                    "recommended_action": "Review whether this zero-variance column should be dropped before modeling.",
                }
            )

        mixed = col_p.get("mixed_types", {})
        if mixed.get("is_mixed"):
            inv_cnt = mixed.get("invalid_numeric_count", 0)
            ratio = inv_cnt / n_rows
            consistency_penalties += min(1.0, ratio + 0.1) / n_cols
            issues.append(
                {
                    "id": f"cons_mixed_{col_name}",
                    "dimension": "Consistency",
                    "severity": "high",
                    "column": col_name,
                    "affected_records": inv_cnt,
                    "description": (
                        f"Column '{col_name}' mixes numeric values and non-numeric text "
                        f"({inv_cnt} non-numeric entries)."
                    ),
                    "recommended_action": "Clean invalid strings and convert column to a consistent numeric data type.",
                }
            )

        cat_stats = col_p.get("categorical_stats")
        if cat_stats and cat_stats.get("inconsistent_categories"):
            variants_list = cat_stats["inconsistent_categories"]
            all_variants = {v for grp in variants_list for v in grp["variants"]}
            affected = int(df[col_name].dropna().astype(str).isin(all_variants).sum())
            consistency_penalties += min(0.8, (len(variants_list) * 0.15)) / n_cols
            issues.append(
                {
                    "id": f"cons_cat_{col_name}",
                    "dimension": "Consistency",
                    "severity": "medium",
                    "column": col_name,
                    "affected_records": affected,
                    "description": (
                        f"Column '{col_name}' has {len(variants_list)} category group(s) with inconsistent casing or whitespace "
                        f"(e.g., {', '.join(variants_list[0]['variants'][:3])})."
                    ),
                    "recommended_action": "Apply whitespace trimming and case normalization in Data Preprocessing.",
                }
            )

    consistency_score = round(max(0.0, min(100.0, 100.0 * (1.0 - consistency_penalties))), 2)

    # 4. Validity (user-defined domain rules; Not Evaluated if no rules exist)
    validity_score: Optional[float] = None
    validity_status = "not_evaluated"
    validity_details = (
        "Not Evaluated: Validity depends on domain-specific constraints. "
        "Add validation rules (numeric ranges, allowed categories, required columns, or unique IDs) to score Validity."
    )

    if rules:
        validity_status = "evaluated"
        rule_scores: List[float] = []
        for idx, rule in enumerate(rules):
            rtype = rule.get("rule_type")
            col = rule.get("column")
            rule_id = rule.get("id") or f"rule_{idx + 1}"

            if rtype == "required_column":
                exists = col in df.columns
                if not exists:
                    rule_scores.append(0.0)
                    issues.append(
                        {
                            "id": f"val_{rule_id}",
                            "dimension": "Validity",
                            "severity": "high",
                            "column": col,
                            "affected_records": n_rows,
                            "description": f"Required column '{col}' is missing from the dataset.",
                            "recommended_action": "Verify source schema or restore the missing required column.",
                        }
                    )
                else:
                    null_cnt = int(df[col].isna().sum())
                    rule_scores.append(100.0 * (1.0 - null_cnt / n_rows))
                    if null_cnt > 0:
                        issues.append(
                            {
                                "id": f"val_{rule_id}",
                                "dimension": "Validity",
                                "severity": "high",
                                "column": col,
                                "affected_records": null_cnt,
                                "description": f"Required column '{col}' contains {null_cnt} null value(s).",
                                "recommended_action": "Impute or filter missing records in this required column.",
                            }
                        )
                continue

            if col not in df.columns:
                rule_scores.append(0.0)
                issues.append(
                    {
                        "id": f"val_{rule_id}",
                        "dimension": "Validity",
                        "severity": "medium",
                        "column": col,
                        "affected_records": 0,
                        "description": f"Rule target column '{col}' does not exist in current dataset.",
                        "recommended_action": "Update or remove obsolete validation rule.",
                    }
                )
                continue

            series = df[col]
            non_null = series.dropna()
            denom = max(1, len(non_null))

            if rtype == "numeric_range":
                min_v = rule.get("min_value")
                max_v = rule.get("max_value")
                num = pd.to_numeric(non_null, errors="coerce")
                invalid_mask = num.isna()
                if min_v is not None:
                    invalid_mask = invalid_mask | (num < float(min_v))
                if max_v is not None:
                    invalid_mask = invalid_mask | (num > float(max_v))
                bad_cnt = int(invalid_mask.sum())
                rule_scores.append(100.0 * (1.0 - bad_cnt / denom))
                if bad_cnt > 0:
                    issues.append(
                        {
                            "id": f"val_{rule_id}",
                            "dimension": "Validity",
                            "severity": "high" if bad_cnt / denom >= 0.1 else "medium",
                            "column": col,
                            "affected_records": bad_cnt,
                            "description": f"{bad_cnt} record(s) in '{col}' violate range [{min_v}, {max_v}].",
                            "recommended_action": "Inspect out-of-range records and filter, clip, or correct invalid entries.",
                        }
                    )

            elif rtype == "allowed_categories":
                allowed = {str(v) for v in (rule.get("allowed_values") or [])}
                bad_mask = ~non_null.astype(str).isin(allowed)
                bad_cnt = int(bad_mask.sum())
                rule_scores.append(100.0 * (1.0 - bad_cnt / denom))
                if bad_cnt > 0:
                    issues.append(
                        {
                            "id": f"val_{rule_id}",
                            "dimension": "Validity",
                            "severity": "medium",
                            "column": col,
                            "affected_records": bad_cnt,
                            "description": f"{bad_cnt} record(s) in '{col}' have values outside allowed categories.",
                            "recommended_action": "Normalize or replace unexpected category labels.",
                        }
                    )

            elif rtype == "unique_identifier":
                dup_id_cnt = int(non_null.duplicated().sum())
                rule_scores.append(100.0 * (1.0 - dup_id_cnt / denom))
                if dup_id_cnt > 0:
                    issues.append(
                        {
                            "id": f"val_{rule_id}",
                            "dimension": "Validity",
                            "severity": "high",
                            "column": col,
                            "affected_records": dup_id_cnt,
                            "description": f"Identifier column '{col}' contains {dup_id_cnt} duplicate ID(s).",
                            "recommended_action": "Investigate duplicate identifiers in Duplicate Records.",
                        }
                    )

        if rule_scores:
            validity_score = round(float(np.mean(rule_scores)), 2)
            validity_details = f"Evaluated across {len(rule_scores)} user-defined validation rule(s)."

    dimensions = [
        {
            "name": "Completeness",
            "key": "completeness",
            "score": completeness_score,
            "status": "evaluated",
            "weight": w["completeness"],
            "details": f"{total_cells - missing_cells} of {total_cells} cells are non-null ({100 - summary['missing_cells_pct']:.2f}% populated).",
        },
        {
            "name": "Uniqueness",
            "key": "uniqueness",
            "score": uniqueness_score,
            "status": "evaluated",
            "weight": w["uniqueness"],
            "details": f"{dup_rows} exact duplicate row(s) detected out of {n_rows} total rows.",
        },
        {
            "name": "Consistency",
            "key": "consistency",
            "score": consistency_score,
            "status": "evaluated",
            "weight": w["consistency"],
            "details": "Checks mixed data types, inconsistent categorical casing/whitespace, and empty/constant columns.",
        },
        {
            "name": "Validity",
            "key": "validity",
            "score": validity_score,
            "status": validity_status,
            "weight": w["validity"],
            "details": validity_details,
        },
    ]

    evaluated_dims = [d for d in dimensions if d["status"] == "evaluated" and d["score"] is not None]
    total_active_weight = sum(d["weight"] for d in evaluated_dims)
    if total_active_weight <= 0:
        overall_score = round(float(np.mean([d["score"] for d in evaluated_dims])), 2) if evaluated_dims else 0.0
        for d in dimensions:
            d["normalized_weight"] = round(1.0 / len(evaluated_dims), 4) if d in evaluated_dims else 0.0
    else:
        weighted_sum = 0.0
        for d in dimensions:
            if d in evaluated_dims:
                norm_w = d["weight"] / total_active_weight
                d["normalized_weight"] = round(norm_w, 4)
                weighted_sum += norm_w * d["score"]
            else:
                d["normalized_weight"] = 0.0
        overall_score = round(weighted_sum, 2)

    severity_order = {"high": 0, "medium": 1, "low": 2}
    issues.sort(key=lambda x: (severity_order.get(x["severity"], 3), -x["affected_records"]))

    active_terms = " + ".join(
        f"{d['normalized_weight']:.2f} × {d['name']} ({d['score']:.1f})"
        for d in dimensions
        if d["status"] == "evaluated"
    )

    return sanitize_for_json(
        {
            "overall_score": overall_score,
            "label": "Heuristic Data Quality Indicator",
            "disclaimer": (
                "This score is a transparent, heuristic data quality indicator derived from structural "
                "completeness, uniqueness, consistency, and user-defined validity rules. It is NOT a "
                "guarantee of machine learning readiness, and it intentionally avoids penalizing valid "
                "statistical outliers or legitimate repeated observations."
            ),
            "dimensions": dimensions,
            "issues": issues,
            "formula_explanation": f"Overall Score = {active_terms} = {overall_score:.2f} / 100",
            "validation_rules": rules,
            "weights": w,
        }
    )
