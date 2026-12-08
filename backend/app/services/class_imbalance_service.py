from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from app.core.exceptions import InvalidOperationError
from app.utils.serialization import sanitize_for_json


def analyze_class_imbalance(df: pd.DataFrame, target_column: str) -> Dict[str, Any]:
    """Inspect class distribution, imbalance ratio, SMOTE feasibility, and technique trade-offs."""
    if target_column not in df.columns:
        raise InvalidOperationError(f"Target column '{target_column}' was not found.")

    non_null = df[target_column].dropna()
    if non_null.empty:
        raise InvalidOperationError(f"Target column '{target_column}' contains only missing values.")

    n_unique = int(non_null.nunique())
    if n_unique < 2:
        raise InvalidOperationError(
            f"Target column '{target_column}' has only {n_unique} unique class; at least 2 classes are needed."
        )
    if pd.api.types.is_float_dtype(non_null) and n_unique > 25:
        raise InvalidOperationError(
            f"Target column '{target_column}' appears continuous ({n_unique} unique floats). "
            "Select a categorical or discrete target variable for class imbalance analysis."
        )

    vc = non_null.astype(str).value_counts()
    total = int(vc.sum())
    classes: List[Dict[str, Any]] = []
    for label, count in vc.items():
        cnt = int(count)
        classes.append(
            {
                "label": str(label),
                "count": cnt,
                "percentage": round((cnt / max(1, total)) * 100, 2),
            }
        )

    majority = classes[0]
    minority = classes[-1]
    imbalance_ratio = round(majority["count"] / max(1, minority["count"]), 2)
    severity = (
        "severe"
        if imbalance_ratio >= 5.0
        else "moderate"
        if imbalance_ratio >= 2.0
        else "balanced"
    )

    min_count = minority["count"]
    # For SMOTE with default k=5, training split (~75-80%) needs >= 6 minority samples
    estimated_train_min = int(min_count * 0.75)
    smote_feasible = estimated_train_min >= 2
    recommended_k = min(5, max(1, estimated_train_min - 1)) if smote_feasible else 0
    smote_warning = None
    if min_count < 8:
        smote_warning = (
            f"Minority class '{minority['label']}' has only {min_count} total sample(s) "
            f"(~{estimated_train_min} in an 80% training split). "
            + (
                f"Standard SMOTE (k=5) requires >=6 training samples; reduce k_neighbors to {recommended_k} or use Random Oversampling / Class Weighting."
                if smote_feasible
                else "Too few observations in the minority class for SMOTE interpolation; use Class Weighting or Random Oversampling."
            )
        )

    techniques = [
        {
            "id": "class_weight",
            "name": "Class Weighting (Cost-Sensitive Learning)",
            "recommended": severity != "balanced",
            "advantages": [
                "Modifies the loss function without fabricating synthetic observations or discarding real data.",
                "Works reliably even when the minority class has very few samples.",
                "Zero risk of resampling leakage.",
            ],
            "disadvantages": [
                "Not natively supported by every estimator (e.g., standard KNN or GaussianNB).",
                "Can shift predicted probabilities away from true prior calibration.",
            ],
        },
        {
            "id": "smote",
            "name": "SMOTE (Synthetic Minority Over-sampling Technique)",
            "recommended": severity != "balanced" and smote_feasible and min_count >= 6,
            "feasible": smote_feasible,
            "recommended_k_neighbors": recommended_k,
            "advantages": [
                "Generates new minority examples by interpolating between nearest neighbors rather than duplicating rows.",
                "Often improves decision boundaries over naive oversampling.",
            ],
            "disadvantages": [
                "Requires strictly numerical (already encoded/imputed) features inside the training pipeline.",
                "Fails or becomes noisy when minority class counts are very small (<6) or classes overlap heavily.",
            ],
        },
        {
            "id": "random_oversample",
            "name": "Random Oversampling",
            "recommended": severity == "severe" and not smote_feasible,
            "advantages": [
                "Simple, fast, and works with any minority count (>=1).",
                "Retains all majority-class information.",
            ],
            "disadvantages": [
                "Duplicates exact minority rows, increasing risk of overfitting to minority noise.",
            ],
        },
        {
            "id": "random_undersample",
            "name": "Random Undersampling",
            "recommended": False,
            "advantages": [
                "Reduces training time on massive imbalanced datasets.",
                "Avoids creating synthetic minority points.",
            ],
            "disadvantages": [
                "Discards real majority-class observations, losing potentially valuable information on small/medium datasets.",
            ],
        },
    ]

    return sanitize_for_json(
        {
            "target_column": target_column,
            "total_valid_records": total,
            "missing_target_count": int(df[target_column].isna().sum()),
            "num_classes": len(classes),
            "classes": classes,
            "majority_class": majority,
            "minority_class": minority,
            "imbalance_ratio": imbalance_ratio,
            "severity": severity,
            "smote_feasible": smote_feasible,
            "smote_warning": smote_warning,
            "techniques": techniques,
            "leakage_rule": (
                "Important: Resampling techniques (SMOTE, Random Oversampling, Random Undersampling) MUST ONLY "
                "be applied to the training fold/split inside the ML pipeline—never to the held-out test set. "
                "Evaluating on resampled test data produces artificially inflated and invalid metrics."
            ),
        }
    )
