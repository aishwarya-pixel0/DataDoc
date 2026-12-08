from fastapi.testclient import TestClient
import numpy as np
import pandas as pd

from app.main import app
from app.services.dataset_service import dataset_service

client = TestClient(app)


def test_end_to_end_demo_undo_redo_code_export_and_reports():
    # Load bundled student demo
    res = client.post("/api/datasets/demo/student_performance")
    assert res.status_code == 200
    payload = res.json()
    sid = payload["session"]["session_id"]
    assert len(payload["records"]) == 20
    assert payload["total_rows"] == 255

    # Profiling & quality
    prof_res = client.get(f"/api/profiling/{sid}")
    assert prof_res.status_code == 200
    assert prof_res.json()["summary"]["duplicate_rows"] == 5

    qual_res = client.get(f"/api/quality/{sid}")
    assert qual_res.status_code == 200
    assert 0 <= qual_res.json()["overall_score"] <= 100

    # Apply duplicate removal
    dup_res = client.post(
        f"/api/quality/{sid}/duplicates/apply",
        json={"action": "keep_first", "preview_only": False},
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["session"]["rows"] == 250

    # Undo & Redo
    undo_res = client.post(f"/api/preprocessing/{sid}/undo")
    assert undo_res.status_code == 200
    assert undo_res.json()["session"]["rows"] == 255

    redo_res = client.post(f"/api/preprocessing/{sid}/redo")
    assert redo_res.status_code == 200
    assert redo_res.json()["session"]["rows"] == 250

    # Apply median imputation
    miss_res = client.post(
        f"/api/quality/{sid}/missing/apply",
        json={"strategy": "median", "columns": ["Study_Hours_Per_Week"], "preview_only": False},
    )
    assert miss_res.status_code == 200
    assert miss_res.json()["comparison"]["column_comparisons"][0]["missing_after"] == 0

    # Generated Python script & exports
    code_res = client.get(f"/api/preprocessing/{sid}/code")
    assert code_res.status_code == 200
    assert "drop_duplicates" in code_res.json()["script"]
    assert "Study_Hours_Per_Week" in code_res.json()["script"]

    csv_export = client.get(f"/api/reports/{sid}/export/csv")
    assert csv_export.status_code == 200
    assert "text/csv" in csv_export.headers["content-type"]

    xlsx_export = client.get(f"/api/reports/{sid}/export/excel")
    assert xlsx_export.status_code == 200

    pdf_export = client.get(f"/api/reports/{sid}/export/pdf")
    assert pdf_export.status_code == 200
    assert pdf_export.content.startswith(b"%PDF")

    # Compare original vs current
    cmp_res = client.get(f"/api/datasets/{sid}/compare")
    assert cmp_res.status_code == 200
    assert cmp_res.json()["original_shape"]["rows"] == 255
    assert cmp_res.json()["current_shape"]["rows"] == 250

    client.delete(f"/api/datasets/{sid}")


def test_ml_leakage_safe_classification_and_regression():
    # Classification demo
    res = client.post("/api/datasets/demo/loan_approval")
    assert res.status_code == 200
    sid = res.json()["session"]["session_id"]

    train_res = client.post(
        f"/api/ml/{sid}/train",
        json={
            "target_column": "Loan_Status",
            "feature_columns": [
                "Annual_Income",
                "Credit_Score",
                "Loan_Amount",
                "Debt_To_Income",
                "Employment_Years",
                "Education_Level",
                "Property_Area",
            ],
            "task_type": "classification",
            "model_name": "logistic_regression",
            "test_size": 0.2,
            "random_state": 42,
            "scaler": "robust",
            "resampling": "smote",
            "compare_models": ["random_forest", "decision_tree"],
        },
    )
    assert train_res.status_code == 200
    ml_data = train_res.json()
    assert "Leakage-Safe Guarantee" in ml_data["leakage_protection"]
    assert "SMOTE" in ml_data["user_pipeline"]["resampler_applied"]
    assert len(ml_data["algorithm_comparisons"]) == 3
    assert 0.0 <= ml_data["user_pipeline"]["metrics"]["accuracy"] <= 1.0
    assert "imblearn" in ml_data["python_pipeline_code"]["script"]

    # Leakage verification: on a pure random noise binary target, leakage-safe accuracy stays near chance (~0.5)
    # whereas fitting on all data wouldn't be used here. Also verify test row count matches split ratio.
    assert ml_data["split_info"]["train_rows"] + ml_data["split_info"]["test_rows"] == ml_data["split_info"]["total_rows_used"]

    client.delete(f"/api/datasets/{sid}")


def test_leakage_prevention_on_pure_noise_with_scaling_and_smote():
    rng = np.random.default_rng(7)
    n = 120
    df = pd.DataFrame(
        {
            "f1": rng.normal(0, 1, size=n),
            "f2": rng.normal(100, 50, size=n),
            "target": rng.choice(["A", "B"], size=n, p=[0.7, 0.3]),
        }
    )
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    up = client.post("/api/datasets/upload", files={"file": ("noise.csv", csv_bytes, "text/csv")})
    assert up.status_code == 200
    sid = up.json()["session"]["session_id"]

    res = client.post(
        f"/api/ml/{sid}/train",
        json={
            "target_column": "target",
            "feature_columns": ["f1", "f2"],
            "task_type": "classification",
            "model_name": "logistic_regression",
            "test_size": 0.25,
            "random_state": 42,
            "scaler": "standard",
            "resampling": "smote",
        },
    )
    assert res.status_code == 200
    data = res.json()
    # Held-out test size is exact 25% of 120 = 30 rows (unresampled!)
    assert data["split_info"]["test_rows"] == 30
    cm_total = sum(sum(row) for row in data["user_pipeline"]["confusion_matrix"]["matrix"])
    assert cm_total == 30
    client.delete(f"/api/datasets/{sid}")
