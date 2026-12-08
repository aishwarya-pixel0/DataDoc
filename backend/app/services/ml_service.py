from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE, RandomOverSampler
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.under_sampling import RandomUnderSampler
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder, OrdinalEncoder, RobustScaler, StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from app.core.config import settings
from app.core.exceptions import InvalidOperationError
from app.services.code_generator import generate_ml_pipeline_code
from app.utils.serialization import sanitize_for_json

CLASSIFICATION_MODELS = {
    "logistic_regression": "Logistic Regression",
    "knn": "K-Nearest Neighbors",
    "decision_tree": "Decision Tree",
    "random_forest": "Random Forest",
    "svm": "Support Vector Machine (SVC)",
    "naive_bayes": "Gaussian Naive Bayes",
}

REGRESSION_MODELS = {
    "linear_regression": "Linear Regression",
    "ridge": "Ridge Regression",
    "decision_tree_regressor": "Decision Tree Regressor",
    "random_forest_regressor": "Random Forest Regressor",
}


def _build_estimator(
    task_type: str,
    model_name: str,
    hyperparameters: Dict[str, Any],
    random_state: int,
    use_class_weight: bool,
) -> Any:
    hp = hyperparameters or {}
    cw = "balanced" if use_class_weight else None

    if task_type == "classification":
        if model_name == "logistic_regression":
            return LogisticRegression(
                C=float(hp.get("C", 1.0)),
                max_iter=min(2000, int(hp.get("max_iter", 1000))),
                class_weight=cw,
                random_state=random_state,
            )
        if model_name == "knn":
            return KNeighborsClassifier(
                n_neighbors=max(1, min(50, int(hp.get("n_neighbors", 5)))),
                weights=str(hp.get("weights", "uniform")),
            )
        if model_name == "decision_tree":
            max_d = hp.get("max_depth")
            return DecisionTreeClassifier(
                max_depth=int(max_d) if max_d not in (None, "", 0) else None,
                min_samples_split=max(2, int(hp.get("min_samples_split", 2))),
                class_weight=cw,
                random_state=random_state,
            )
        if model_name == "random_forest":
            max_d = hp.get("max_depth")
            return RandomForestClassifier(
                n_estimators=max(10, min(300, int(hp.get("n_estimators", 100)))),
                max_depth=int(max_d) if max_d not in (None, "", 0) else None,
                class_weight=cw,
                random_state=random_state,
            )
        if model_name == "svm":
            return SVC(
                C=float(hp.get("C", 1.0)),
                kernel=str(hp.get("kernel", "rbf")),
                probability=True,
                class_weight=cw,
                random_state=random_state,
            )
        if model_name == "naive_bayes":
            return GaussianNB(var_smoothing=float(hp.get("var_smoothing", 1e-9)))
        raise InvalidOperationError(f"Unsupported classification model '{model_name}'.")

    if task_type == "regression":
        if model_name == "linear_regression":
            return LinearRegression()
        if model_name == "ridge":
            return Ridge(alpha=float(hp.get("alpha", 1.0)), random_state=random_state)
        if model_name == "decision_tree_regressor":
            max_d = hp.get("max_depth")
            return DecisionTreeRegressor(
                max_depth=int(max_d) if max_d not in (None, "", 0) else None,
                min_samples_split=max(2, int(hp.get("min_samples_split", 2))),
                random_state=random_state,
            )
        if model_name == "random_forest_regressor":
            max_d = hp.get("max_depth")
            return RandomForestRegressor(
                n_estimators=max(10, min(300, int(hp.get("n_estimators", 100)))),
                max_depth=int(max_d) if max_d not in (None, "", 0) else None,
                random_state=random_state,
            )
        raise InvalidOperationError(f"Unsupported regression model '{model_name}'.")

    raise InvalidOperationError(f"Unsupported task_type '{task_type}'.")


def _build_preprocessor(
    numeric_cols: List[str],
    categorical_cols: List[str],
    num_imputer: str,
    cat_imputer: str,
    scaler: str,
    encoder: str,
) -> ColumnTransformer:
    num_steps: List[tuple] = [("imputer", SimpleImputer(strategy=num_imputer))]
    if scaler == "standard":
        num_steps.append(("scaler", StandardScaler()))
    elif scaler == "minmax":
        num_steps.append(("scaler", MinMaxScaler()))
    elif scaler == "robust":
        num_steps.append(("scaler", RobustScaler()))

    cat_imp_kwargs: Dict[str, Any] = {"strategy": cat_imputer}
    if cat_imputer == "constant":
        cat_imp_kwargs["fill_value"] = "Missing"

    if encoder == "ordinal":
        enc = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    else:
        enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False)

    cat_steps = [
        ("imputer", SimpleImputer(**cat_imp_kwargs)),
        ("encoder", enc),
    ]

    transformers = []
    if numeric_cols:
        transformers.append(("num", Pipeline(steps=num_steps), numeric_cols))
    if categorical_cols:
        transformers.append(("cat", Pipeline(steps=cat_steps), categorical_cols))

    return ColumnTransformer(transformers=transformers, remainder="drop")


def _evaluate_single_pipeline(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    numeric_cols: List[str],
    categorical_cols: List[str],
    task_type: str,
    model_name: str,
    hyperparameters: Dict[str, Any],
    random_state: int,
    num_imputer: str,
    cat_imputer: str,
    scaler: str,
    encoder: str,
    resampling: str,
) -> Dict[str, Any]:
    preprocessor = _build_preprocessor(
        numeric_cols=numeric_cols,
        categorical_cols=categorical_cols,
        num_imputer=num_imputer,
        cat_imputer=cat_imputer,
        scaler=scaler,
        encoder=encoder,
    )

    use_class_weight = (task_type == "classification") and (resampling == "class_weight")
    estimator = _build_estimator(
        task_type=task_type,
        model_name=model_name,
        hyperparameters=hyperparameters,
        random_state=random_state,
        use_class_weight=use_class_weight,
    )

    steps: List[tuple] = [("preprocessor", preprocessor)]
    resampler_applied = "none"

    if task_type == "classification" and resampling in {"smote", "random_oversample", "random_undersample"}:
        min_train_count = int(y_train.value_counts().min())
        if resampling == "smote":
            if min_train_count < 2:
                raise InvalidOperationError(
                    f"SMOTE requires at least 2 training samples in every class (minority training count is {min_train_count})."
                )
            k = min(5, min_train_count - 1)
            steps.append(("resampler", SMOTE(k_neighbors=k, random_state=random_state)))
            resampler_applied = f"SMOTE (k={k}, train-only)"
        elif resampling == "random_oversample":
            steps.append(("resampler", RandomOverSampler(random_state=random_state)))
            resampler_applied = "RandomOverSampler (train-only)"
        elif resampling == "random_undersample":
            steps.append(("resampler", RandomUnderSampler(random_state=random_state)))
            resampler_applied = "RandomUnderSampler (train-only)"

        steps.append(("model", estimator))
        pipe = ImbPipeline(steps=steps)
    else:
        if use_class_weight:
            resampler_applied = "class_weight='balanced'"
        steps.append(("model", estimator))
        pipe = Pipeline(steps=steps)

    start_t = time.perf_counter()
    pipe.fit(X_train, y_train)
    y_pred = pipe.predict(X_test)
    elapsed = round(time.perf_counter() - start_t, 4)

    result: Dict[str, Any] = {
        "model_name": model_name,
        "model_label": (CLASSIFICATION_MODELS if task_type == "classification" else REGRESSION_MODELS)[model_name],
        "training_time_seconds": elapsed,
        "resampler_applied": resampler_applied,
        "preprocessing": {
            "num_imputer": num_imputer,
            "cat_imputer": cat_imputer,
            "scaler": scaler,
            "encoder": encoder,
            "resampling": resampling,
        },
    }

    if task_type == "classification":
        labels = [str(lbl) for lbl in sorted(y_train.unique().tolist(), key=str)]
        y_test_str = y_test.astype(str)
        y_pred_str = pd.Series(y_pred).astype(str)
        avg = "binary" if len(labels) == 2 else "weighted"
        pos_label = labels[1] if len(labels) == 2 else None

        acc = float(accuracy_score(y_test_str, y_pred_str))
        if avg == "binary":
            prec = float(precision_score(y_test_str, y_pred_str, pos_label=pos_label, zero_division=0))
            rec = float(recall_score(y_test_str, y_pred_str, pos_label=pos_label, zero_division=0))
            f1 = float(f1_score(y_test_str, y_pred_str, pos_label=pos_label, zero_division=0))
        else:
            prec = float(precision_score(y_test_str, y_pred_str, average="weighted", zero_division=0))
            rec = float(recall_score(y_test_str, y_pred_str, average="weighted", zero_division=0))
            f1 = float(f1_score(y_test_str, y_pred_str, average="weighted", zero_division=0))

        roc_auc = None
        if hasattr(pipe, "predict_proba"):
            try:
                proba = pipe.predict_proba(X_test)
                if len(labels) == 2 and proba.shape[1] == 2:
                    roc_auc = float(roc_auc_score((y_test_str == pos_label).astype(int), proba[:, 1]))
                elif len(labels) > 2:
                    roc_auc = float(roc_auc_score(y_test_str, proba, multi_class="ovr", average="weighted"))
            except Exception:
                roc_auc = None

        cm = confusion_matrix(y_test_str, y_pred_str, labels=labels).tolist()
        cls_report = classification_report(y_test_str, y_pred_str, output_dict=True, zero_division=0)

        result["metrics"] = {
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        }
        result["confusion_matrix"] = {"labels": labels, "matrix": cm}
        result["classification_report"] = cls_report
    else:
        y_t = pd.to_numeric(y_test, errors="coerce")
        y_p = pd.to_numeric(pd.Series(y_pred), errors="coerce")
        mae = float(mean_absolute_error(y_t, y_p))
        mse = float(mean_squared_error(y_t, y_p))
        rmse = float(np.sqrt(mse))
        r2 = float(r2_score(y_t, y_p))
        result["metrics"] = {
            "mae": round(mae, 4),
            "mse": round(mse, 4),
            "rmse": round(rmse, 4),
            "r2": round(r2, 4),
        }

    return result


def run_ml_experiment(
    df: pd.DataFrame,
    filename: str,
    file_type: str,
    target_column: str,
    feature_columns: List[str],
    task_type: str,
    model_name: str,
    test_size: float = 0.2,
    random_state: int = 42,
    hyperparameters: Optional[Dict[str, Any]] = None,
    num_imputer: str = "median",
    cat_imputer: str = "most_frequent",
    scaler: str = "standard",
    encoder: str = "onehot",
    resampling: str = "none",
    compare_models: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Train and evaluate a user-configured ML pipeline alongside a baseline pipeline
    and optional alternative algorithms using the identical held-out test set.
    """
    if target_column not in df.columns:
        raise InvalidOperationError(f"Target column '{target_column}' was not found.")
    if not feature_columns:
        raise InvalidOperationError("Select at least one input feature column.")
    missing_feats = [c for c in feature_columns if c not in df.columns or c == target_column]
    if missing_feats:
        raise InvalidOperationError(f"Invalid feature column(s): {', '.join(missing_feats)}")
    if not (0.1 <= test_size <= 0.5):
        raise InvalidOperationError("Test split ratio must be between 0.10 and 0.50.")

    work_df = df.dropna(subset=[target_column]).copy()
    if len(work_df) > settings.MAX_ML_ROWS:
        work_df = work_df.sample(n=settings.MAX_ML_ROWS, random_state=random_state)

    if len(work_df) < 15:
        raise InvalidOperationError("At least 15 non-null target rows are required for train-test evaluation.")

    X = work_df[feature_columns].copy()
    y = work_df[target_column].copy()

    if task_type == "regression":
        y_num = pd.to_numeric(y, errors="coerce")
        valid_y = y_num.notna()
        if valid_y.sum() < 15:
            raise InvalidOperationError(f"Target '{target_column}' does not have enough numerical values for regression.")
        X = X.loc[valid_y]
        y = y_num.loc[valid_y]
        stratify_arg = None
    elif task_type == "classification":
        y = y.astype(str)
        vc = y.value_counts()
        if len(vc) < 2:
            raise InvalidOperationError("Classification requires at least 2 distinct target classes.")
        if len(vc) > 25:
            raise InvalidOperationError(
                f"Target '{target_column}' has {len(vc)} classes. Use Regression for continuous targets."
            )
        stratify_arg = y if int(vc.min()) >= 2 else None
    else:
        raise InvalidOperationError(f"Unsupported task_type '{task_type}'.")

    # Determine column types from X only (or schema), keeping missing-value handling inside Pipeline
    numeric_cols = [c for c in feature_columns if pd.api.types.is_numeric_dtype(X[c])]
    categorical_cols = [c for c in feature_columns if c not in numeric_cols]
    for c in categorical_cols:
        X[c] = X[c].where(X[c].isna(), X[c].astype(str))

    # Split BEFORE any imputation, scaling, encoding, or resampling to prevent data leakage
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=stratify_arg,
    )

    # 1. User-configured pipeline
    user_result = _evaluate_single_pipeline(
        X_train=X_train,
        X_test=X_test,
        y_train=y_train,
        y_test=y_test,
        numeric_cols=numeric_cols,
        categorical_cols=categorical_cols,
        task_type=task_type,
        model_name=model_name,
        hyperparameters=hyperparameters or {},
        random_state=random_state,
        num_imputer=num_imputer,
        cat_imputer=cat_imputer,
        scaler=scaler,
        encoder=encoder,
        resampling=resampling,
    )

    # 2. Baseline pipeline (same model, minimal preprocessing: median/mode impute, onehot, no scaling/resampling)
    baseline_result = _evaluate_single_pipeline(
        X_train=X_train,
        X_test=X_test,
        y_train=y_train,
        y_test=y_test,
        numeric_cols=numeric_cols,
        categorical_cols=categorical_cols,
        task_type=task_type,
        model_name=model_name,
        hyperparameters={},
        random_state=random_state,
        num_imputer="median",
        cat_imputer="most_frequent",
        scaler="none",
        encoder="onehot",
        resampling="none",
    )

    # 3. Algorithm comparison on identical held-out test set
    valid_pool = CLASSIFICATION_MODELS if task_type == "classification" else REGRESSION_MODELS
    comparison_names = [m for m in (compare_models or []) if m in valid_pool]
    if model_name not in comparison_names:
        comparison_names = [model_name] + comparison_names

    algorithm_comparisons: List[Dict[str, Any]] = []
    for cmp_name in comparison_names:
        if cmp_name == model_name:
            algorithm_comparisons.append(user_result)
        else:
            try:
                cmp_res = _evaluate_single_pipeline(
                    X_train=X_train,
                    X_test=X_test,
                    y_train=y_train,
                    y_test=y_test,
                    numeric_cols=numeric_cols,
                    categorical_cols=categorical_cols,
                    task_type=task_type,
                    model_name=cmp_name,
                    hyperparameters={},
                    random_state=random_state,
                    num_imputer=num_imputer,
                    cat_imputer=cat_imputer,
                    scaler=scaler,
                    encoder=encoder,
                    resampling=resampling,
                )
                algorithm_comparisons.append(cmp_res)
            except Exception as exc:
                algorithm_comparisons.append(
                    {
                        "model_name": cmp_name,
                        "model_label": valid_pool[cmp_name],
                        "error": str(exc),
                    }
                )

    pipeline_code = generate_ml_pipeline_code(
        filename=filename,
        file_type=file_type,
        target_column=target_column,
        feature_columns=feature_columns,
        task_type=task_type,
        model_name=model_name,
        test_size=test_size,
        random_state=random_state,
        num_imputer=num_imputer,
        cat_imputer=cat_imputer,
        scaler=scaler,
        resampling=resampling,
    )

    return sanitize_for_json(
        {
            "task_type": task_type,
            "target_column": target_column,
            "feature_columns": feature_columns,
            "numeric_features": numeric_cols,
            "categorical_features": categorical_cols,
            "split_info": {
                "total_rows_used": int(len(X)),
                "train_rows": int(len(X_train)),
                "test_rows": int(len(X_test)),
                "test_size": test_size,
                "random_state": random_state,
                "stratified": stratify_arg is not None,
            },
            "leakage_protection": (
                "Leakage-Safe Guarantee: train_test_split executed first. Imputers, scalers, encoders, "
                "and any resampling were fit strictly inside a Scikit-learn/Imbalanced-learn Pipeline on X_train only; "
                "X_test remained completely isolated until final metric evaluation."
            ),
            "user_pipeline": user_result,
            "baseline_pipeline": baseline_result,
            "algorithm_comparisons": algorithm_comparisons,
            "python_pipeline_code": pipeline_code,
        }
    )
