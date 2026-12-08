import math
import numpy as np
import pandas as pd
import pytest

from app.core.exceptions import InvalidDatasetError, InvalidOperationError, UnsupportedFileTypeError
from app.services.class_imbalance_service import analyze_class_imbalance
from app.services.dataset_service import DatasetService
from app.services.duplicate_service import analyze_duplicates, apply_duplicate_treatment
from app.services.feature_service import analyze_features
from app.services.missing_value_service import analyze_missing_values, apply_missing_treatment
from app.services.outlier_service import apply_outlier_treatment, detect_outliers
from app.services.preprocessing_service import execute_transformation
from app.services.profiling_service import profile_dataset
from app.services.quality_service import evaluate_data_quality
from app.services.recommendation_engine import generate_recommendations
from app.utils.serialization import sanitize_csv_cell


def test_profiling_known_statistics_and_constant_column():
    df = pd.DataFrame(
        {
            "x": [10.0, 20.0, 30.0, 40.0, 50.0],
            "const_col": [7, 7, 7, 7, 7],
            "cat_col": [" Alpha", "alpha", "Beta", "Beta", None],
        }
    )
    prof = profile_dataset(df)
    assert prof["summary"]["row_count"] == 5
    assert prof["summary"]["column_count"] == 3
    assert "const_col" in prof["summary"]["constant_columns"]

    x_prof = next(c for c in prof["columns"] if c["column"] == "x")
    ns = x_prof["numerical_stats"]
    assert math.isclose(ns["mean"], 30.0)
    assert math.isclose(ns["median"], 30.0)
    assert math.isclose(ns["min"], 10.0)
    assert math.isclose(ns["max"], 50.0)
    assert math.isclose(ns["q1"], 20.0)
    assert math.isclose(ns["q3"], 40.0)
    assert math.isclose(ns["iqr"], 20.0)
    assert math.isclose(ns["variance"], 250.0)
    assert math.isclose(ns["std"], math.sqrt(250.0))

    cat_prof = next(c for c in prof["columns"] if c["column"] == "cat_col")
    assert cat_prof["missing_count"] == 1
    assert len(cat_prof["categorical_stats"]["inconsistent_categories"]) == 1


def test_iqr_and_zscore_calculations_and_zero_std_safety():
    # Values: [10, 12, 12, 13, 12, 11, 14, 13, 100] -> 100 is clear outlier
    df = pd.DataFrame(
        {
            "val": [10.0, 12.0, 12.0, 13.0, 12.0, 11.0, 14.0, 13.0, 100.0],
            "flat": [5.0] * 9,
        }
    )
    res = detect_outliers(df, column="val", iqr_multiplier=1.5, zscore_threshold=2.5)
    assert 8 in res["iqr"]["outlier_indices"]
    assert 8 in res["zscore"]["outlier_indices"]
    assert res["iqr"]["q1"] == 12.0
    assert res["iqr"]["q3"] == 13.0
    assert res["iqr"]["iqr"] == 1.0
    assert res["iqr"]["upper_bound"] == 14.5

    # Zero std column must not crash or raise ZeroDivisionError
    res_flat = detect_outliers(df, column="flat")
    assert res_flat["zscore"]["zero_std_warning"] is True
    assert res_flat["zscore"]["outlier_count"] == 0


def test_missing_values_and_imputation():
    df = pd.DataFrame(
        {
            "num": [10.0, np.nan, 30.0, 40.0],
            "cat": ["A", None, "A", "B"],
        }
    )
    analysis = analyze_missing_values(df)
    assert analysis["summary"]["total_missing_cells"] == 2
    assert analysis["summary"]["rows_with_missing"] == 1

    new_df, comp, code = apply_missing_treatment(df, strategy="mean", columns=["num"])
    assert new_df["num"].isna().sum() == 0
    assert math.isclose(new_df.loc[1, "num"], (10.0 + 30.0 + 40.0) / 3.0)
    assert "fillna" in code
    assert comp["total_missing_after"] == 1


def test_duplicate_detection_and_treatment():
    df = pd.DataFrame(
        {
            "id": [1, 2, 2, 3],
            "score": [80, 90, 90, 95],
        }
    )
    dup_info = analyze_duplicates(df)
    assert dup_info["summary"]["exact_duplicate_extra_rows"] == 1
    assert dup_info["summary"]["exact_duplicate_involved_rows"] == 2

    dedup_df, impact, _ = apply_duplicate_treatment(df, action="keep_first")
    assert len(dedup_df) == 3
    assert impact["rows_removed"] == 1

    removed_all, _, _ = apply_duplicate_treatment(df, action="remove_all_duplicates")
    assert len(removed_all) == 2


def test_correlation_and_recommendations():
    x = np.arange(1, 31, dtype=float)
    df = pd.DataFrame(
        {
            "x": x,
            "x_copy": x * 2.0 + 1.0,
            "skewed_missing": np.append([1.0] * 25 + [100.0, 200.0, 300.0], [np.nan, np.nan]),
            "const": ["same"] * 30,
        }
    )
    feat = analyze_features(df, correlation_threshold=0.8, multicollinearity_threshold=0.9)
    assert len(feat["correlation"]["strong_positive"]) >= 1
    assert len(feat["correlation"]["multicollinearity_warnings"]) >= 1
    assert "const" in feat["characteristics"]["constant_features"]

    recs = generate_recommendations(df)
    rec_ids = [r["id"] for r in recs["recommendations"]]
    assert "rec_drop_constant_const" in rec_ids
    assert "rec_missing_median_skewed_missing" in rec_ids


def test_quality_not_evaluated_without_rules_and_with_rules():
    df = pd.DataFrame({"age": [20, 25, 150, 30], "dept": ["CS", "CS", "Math", "CS"]})
    q_no_rules = evaluate_data_quality(df)
    val_dim = next(d for d in q_no_rules["dimensions"] if d["key"] == "validity")
    assert val_dim["status"] == "not_evaluated"
    assert val_dim["score"] is None
    assert math.isclose(sum(d["normalized_weight"] for d in q_no_rules["dimensions"]), 1.0, abs_tol=1e-3)

    q_with_rules = evaluate_data_quality(
        df,
        validation_rules=[{"rule_type": "numeric_range", "column": "age", "min_value": 0, "max_value": 120}],
    )
    val_dim_eval = next(d for d in q_with_rules["dimensions"] if d["key"] == "validity")
    assert val_dim_eval["status"] == "evaluated"
    assert val_dim_eval["score"] == 75.0


def test_preprocessing_prerequisites_and_csv_formula_protection():
    df = pd.DataFrame({"neg": [-5.0, 2.0, 4.0], "cat": [" a ", "B", "a"]})
    with pytest.raises(InvalidOperationError):
        execute_transformation(df, operation="log_transform", columns=["neg"])

    out_df, _, _ = execute_transformation(df, operation="normalize_categories", columns=["cat"], params={"case": "title"})
    assert out_df["cat"].tolist() == ["A", "B", "A"]

    assert sanitize_csv_cell("=CMD|'/C calc'!A0") == "'=CMD|'/C calc'!A0"
    assert sanitize_csv_cell("normal text") == "normal text"


def test_upload_validation_and_session_isolation(tmp_path):
    svc = DatasetService()
    with pytest.raises(UnsupportedFileTypeError):
        svc.create_session_from_upload(b"abc", "bad.exe")
    with pytest.raises(InvalidDatasetError):
        svc.create_session_from_upload(b"", "empty.csv")
    with pytest.raises(InvalidDatasetError):
        svc.create_session_from_upload(b"col1,col2\n", "headers_only.csv")

    s1 = svc.create_session_from_upload(b"a,b\n1,2\n3,4\n", "one.csv")
    s2 = svc.create_session_from_upload(b"x,y\n10,20\n", "two.csv")
    assert s1.session_id != s2.session_id
    assert list(svc.get_session(s1.session_id).working_df.columns) == ["a", "b"]
    assert list(svc.get_session(s2.session_id).working_df.columns) == ["x", "y"]
    svc.delete_session(s1.session_id)
    svc.delete_session(s2.session_id)


def test_class_imbalance_smote_feasibility():
    df = pd.DataFrame({"target": ["Maj"] * 20 + ["Min"] * 2, "f": np.arange(22)})
    imb = analyze_class_imbalance(df, "target")
    assert imb["imbalance_ratio"] == 10.0
    assert imb["smote_warning"] is not None
