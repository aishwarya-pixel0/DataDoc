from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.services.dataset_service import DatasetSession
from app.utils.serialization import safe_python_repr


def generate_preprocessing_script(session: DatasetSession) -> Dict[str, Any]:
    """Generate a reproducible Python script and dependency list from session transformation history."""
    timeline = session.history.get_timeline()
    lines: List[str] = [
        '"""',
        f"DataDoctor Reproducible Preprocessing Pipeline",
        f"Source Dataset : {session.filename}",
        f"Session ID     : {session.session_id}",
        f"Applied Steps  : {len(timeline)}",
        '"""',
        "",
        "import numpy as np",
        "import pandas as pd",
        "",
    ]

    if session.file_type == "xlsx":
        sheet_arg = f", sheet_name={session.sheet_name!r}" if session.sheet_name else ""
        lines.append(f"df = pd.read_excel({session.filename!r}{sheet_arg})")
    else:
        sep_arg = f", sep={session.delimiter!r}" if session.delimiter and session.delimiter != "," else ""
        enc_arg = f", encoding={session.encoding!r}" if session.encoding else ""
        lines.append(f"df = pd.read_csv({session.filename!r}{sep_arg}{enc_arg})")

    lines.append("original_df = df.copy()")
    lines.append("")

    dependencies = {"pandas", "numpy"}
    if session.file_type == "xlsx":
        dependencies.add("openpyxl")

    for idx, entry in enumerate(timeline, start=1):
        lines.append(f"# Step {idx}: {entry['description']}")
        if entry["affected_columns"]:
            lines.append(f"# Columns: {', '.join(entry['affected_columns'])}")
        step_code = entry["python_code"].strip()
        if "sklearn" in step_code:
            dependencies.add("scikit-learn")
        lines.append(step_code)
        lines.append("")

    stem = session.filename.rsplit(".", 1)[0]
    output_name = f"cleaned_{stem}.csv"
    lines.append(f"df.to_csv({output_name!r}, index=False)")
    lines.append(f"print('Saved cleaned dataset:', df.shape)")

    script = "\n".join(lines)
    return {
        "filename": f"preprocess_{stem}.py",
        "script": script,
        "step_count": len(timeline),
        "dependencies": sorted(dependencies),
    }


def generate_ml_pipeline_code(
    filename: str,
    file_type: str,
    target_column: str,
    feature_columns: List[str],
    task_type: str,
    model_name: str,
    test_size: float,
    random_state: int,
    num_imputer: str,
    cat_imputer: str,
    scaler: str,
    resampling: str,
) -> Dict[str, Any]:
    """Generate a leakage-safe Scikit-learn / Imbalanced-learn ML pipeline script."""
    deps = ["pandas", "numpy", "scikit-learn"]
    use_imblearn = resampling in {"smote", "random_oversample", "random_undersample"}
    if use_imblearn:
        deps.append("imbalanced-learn")

    model_imports = {
        "logistic_regression": ("from sklearn.linear_model import LogisticRegression", "LogisticRegression(max_iter=1000, random_state=RANDOM_STATE)"),
        "knn": ("from sklearn.neighbors import KNeighborsClassifier", "KNeighborsClassifier()"),
        "decision_tree": ("from sklearn.tree import DecisionTreeClassifier", "DecisionTreeClassifier(random_state=RANDOM_STATE)"),
        "random_forest": ("from sklearn.ensemble import RandomForestClassifier", "RandomForestClassifier(n_estimators=100, random_state=RANDOM_STATE)"),
        "svm": ("from sklearn.svm import SVC", "SVC(probability=True, random_state=RANDOM_STATE)"),
        "naive_bayes": ("from sklearn.naive_bayes import GaussianNB", "GaussianNB()"),
        "linear_regression": ("from sklearn.linear_model import LinearRegression", "LinearRegression()"),
        "ridge": ("from sklearn.linear_model import Ridge", "Ridge(random_state=RANDOM_STATE)"),
        "decision_tree_regressor": ("from sklearn.tree import DecisionTreeRegressor", "DecisionTreeRegressor(random_state=RANDOM_STATE)"),
        "random_forest_regressor": ("from sklearn.ensemble import RandomForestRegressor", "RandomForestRegressor(n_estimators=100, random_state=RANDOM_STATE)"),
    }
    imp_line, model_expr = model_imports.get(
        model_name,
        ("from sklearn.ensemble import RandomForestClassifier", "RandomForestClassifier(random_state=RANDOM_STATE)"),
    )

    scaler_imp = {
        "standard": "StandardScaler",
        "minmax": "MinMaxScaler",
        "robust": "RobustScaler",
    }.get(scaler)

    lines = [
        '"""',
        "DataDoctor Leakage-Safe Machine Learning Pipeline",
        "All imputers, scalers, encoders, and resamplers are fit ONLY on training data.",
        '"""',
        "",
        "import pandas as pd",
        "from sklearn.compose import ColumnTransformer",
        "from sklearn.impute import SimpleImputer",
        "from sklearn.model_selection import train_test_split",
        "from sklearn.preprocessing import OneHotEncoder" + (f", {scaler_imp}" if scaler_imp else ""),
    ]

    if use_imblearn:
        lines.append("from imblearn.pipeline import Pipeline")
        if resampling == "smote":
            lines.append("from imblearn.over_sampling import SMOTE")
        elif resampling == "random_oversample":
            lines.append("from imblearn.over_sampling import RandomOverSampler")
        elif resampling == "random_undersample":
            lines.append("from imblearn.under_sampling import RandomUnderSampler")
    else:
        lines.append("from sklearn.pipeline import Pipeline")

    lines.append(imp_line)
    if task_type == "classification":
        lines.append("from sklearn.metrics import accuracy_score, f1_score, classification_report")
    else:
        lines.append("from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score")

    lines.extend(
        [
            "",
            f"RANDOM_STATE = {random_state}",
            f"df = pd.{'read_excel' if file_type == 'xlsx' else 'read_csv'}({filename!r})",
            f"target_col = {safe_python_repr(target_column)}",
            f"feature_cols = {feature_columns!r}",
            "df = df.dropna(subset=[target_col])",
            "X = df[feature_cols]",
            "y = df[target_col]",
            "",
            "numeric_features = X.select_dtypes(include=['number']).columns.tolist()",
            "categorical_features = [c for c in feature_cols if c not in numeric_features]",
            "",
            f"X_train, X_test, y_train, y_test = train_test_split(",
            f"    X, y, test_size={test_size}, random_state=RANDOM_STATE"
            + (", stratify=y" if task_type == "classification" else "")
            + "\n)",
            "",
            "num_steps = [('imputer', SimpleImputer(strategy=" + repr(num_imputer) + "))]",
        ]
    )
    if scaler_imp:
        lines.append(f"num_steps.append(('scaler', {scaler_imp}()))")

    lines.extend(
        [
            "num_transformer = Pipeline(steps=num_steps)",
            "cat_transformer = Pipeline(steps=[",
            f"    ('imputer', SimpleImputer(strategy={cat_imputer!r}, fill_value='Missing')),",
            "    ('encoder', OneHotEncoder(handle_unknown='ignore', sparse_output=False)),",
            "])",
            "preprocessor = ColumnTransformer(transformers=[",
            "    ('num', num_transformer, numeric_features),",
            "    ('cat', cat_transformer, categorical_features),",
            "])",
            "",
            "pipeline_steps = [('preprocessor', preprocessor)]",
        ]
    )

    if resampling == "smote":
        lines.append("pipeline_steps.append(('resampler', SMOTE(random_state=RANDOM_STATE)))")
    elif resampling == "random_oversample":
        lines.append("pipeline_steps.append(('resampler', RandomOverSampler(random_state=RANDOM_STATE)))")
    elif resampling == "random_undersample":
        lines.append("pipeline_steps.append(('resampler', RandomUnderSampler(random_state=RANDOM_STATE)))")

    lines.extend(
        [
            f"pipeline_steps.append(('model', {model_expr}))",
            "clf = Pipeline(steps=pipeline_steps)",
            "clf.fit(X_train, y_train)",
            "y_pred = clf.predict(X_test)",
        ]
    )

    if task_type == "classification":
        lines.extend(
            [
                "print('Accuracy:', accuracy_score(y_test, y_pred))",
                "print('Weighted F1:', f1_score(y_test, y_pred, average='weighted'))",
                "print(classification_report(y_test, y_pred))",
            ]
        )
    else:
        lines.extend(
            [
                "print('MAE:', mean_absolute_error(y_test, y_pred))",
                "print('RMSE:', mean_squared_error(y_test, y_pred) ** 0.5)",
                "print('R2:', r2_score(y_test, y_pred))",
            ]
        )

    return {
        "script": "\n".join(lines),
        "dependencies": deps,
    }
