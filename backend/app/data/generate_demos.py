"""Deterministic generator for DataDoctor's bundled synthetic demonstration datasets."""
from pathlib import Path
import numpy as np
import pandas as pd


def generate_student_performance(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = 250

    student_ids = [f"STU-{1000 + i}" for i in range(n)]
    ages = rng.integers(18, 26, size=n).astype(float)
    study_hours = np.round(rng.gamma(shape=2.4, scale=5.5, size=n), 1)
    attendance = np.round(np.clip(rng.normal(82, 11, size=n), 35, 100), 1)
    previous_score = np.round(np.clip(rng.normal(68, 14, size=n), 20, 99), 1)
    # Deliberately collinear feature
    assignment_score = np.round(
        np.clip(previous_score * 0.92 + rng.normal(5, 3.2, size=n), 15, 100), 1
    )

    departments = rng.choice(
        ["Computer Science", "Data Science", "Mathematics", "Physics"],
        size=n,
        p=[0.42, 0.28, 0.16, 0.14],
    ).tolist()
    # Introduce inconsistent casing and whitespace
    for idx in [4, 17, 33, 52, 88, 121, 165]:
        departments[idx] = "computer science"
    for idx in [9, 44, 95, 140]:
        departments[idx] = " Computer Science "
    for idx in [27, 73, 190]:
        departments[idx] = "data science "
    for idx in [61, 115]:
        departments[idx] = "CS"

    study_modes = rng.choice(
        ["In-Person", "Hybrid", "Online", "Self-Paced"],
        size=n,
        p=[0.50, 0.28, 0.19, 0.03],
    ).tolist()

    scholarship = rng.choice(["Yes", "No"], size=n, p=[0.32, 0.68]).tolist()
    enrollment_dates = pd.date_range("2024-08-01", periods=n, freq="D").strftime("%Y-%m-%d").tolist()

    raw_final = (
        0.52 * previous_score
        + 0.22 * attendance
        + 0.65 * np.minimum(study_hours, 30)
        + rng.normal(0, 4.5, size=n)
    )
    final_score = np.round(np.clip(raw_final, 18, 100), 1)

    performance_tier = [
        "High" if s >= 78 else ("Medium" if s >= 56 else "Low")
        for s in final_score
    ]

    df = pd.DataFrame(
        {
            "Student_ID": student_ids,
            "Age": ages,
            "Study_Hours_Per_Week": study_hours,
            "Attendance_Pct": attendance,
            "Previous_Score": previous_score,
            "Assignment_Score": assignment_score,
            "Department": departments,
            "Study_Mode": study_modes,
            "Scholarship": scholarship,
            "Campus_Code": ["MAIN-01"] * n,
            "Enrollment_Date": enrollment_dates,
            "Final_Score": final_score,
            "Performance_Tier": performance_tier,
        }
    )

    # Introduce missing values
    df.loc[[2, 14, 29, 48, 77, 103, 144, 189, 212], "Study_Hours_Per_Week"] = np.nan
    df.loc[[5, 19, 36, 62, 91, 118, 155, 178, 204, 231], "Attendance_Pct"] = np.nan
    df.loc[[8, 41, 83, 129, 174, 220], "Previous_Score"] = np.nan
    df.loc[[12, 57, 110, 168, 215], "Department"] = np.nan
    df.loc[[23, 98, 195], "Age"] = np.nan

    # Introduce outliers / invalid values
    df.loc[15, "Age"] = 94.0
    df.loc[102, "Age"] = -2.0
    df.loc[45, "Study_Hours_Per_Week"] = 98.5
    df.loc[160, "Study_Hours_Per_Week"] = 112.0
    df.loc[70, "Attendance_Pct"] = 115.0

    # Introduce exact duplicate rows + duplicate ID
    dups = df.iloc[[3, 21, 55, 108, 142]].copy()
    df = pd.concat([df, dups], ignore_index=True)

    return df


def generate_loan_approval_classification(seed: int = 101) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = 320

    applicant_ids = [f"APP-{5000 + i}" for i in range(n)]
    annual_income = np.round(rng.lognormal(mean=10.9, sigma=0.55, size=n), 0)
    monthly_income = np.round(annual_income / 12.0 + rng.normal(0, 120, size=n), 2)
    credit_score = np.round(np.clip(rng.normal(670, 72, size=n), 320, 850), 0)
    loan_amount = np.round(np.clip(annual_income * rng.uniform(0.15, 0.55, size=n), 3000, 180000), 0)
    dti = np.round(np.clip(rng.beta(2.2, 5.2, size=n) * 0.65, 0.04, 0.72), 3)
    emp_years = np.round(np.clip(rng.exponential(scale=5.2, size=n), 0, 35), 1)

    education = rng.choice(
        ["Graduate", "Undergraduate", "Postgraduate", "High School"],
        size=n,
        p=[0.46, 0.30, 0.20, 0.04],
    ).tolist()
    for idx in [6, 38, 94, 152, 211]:
        education[idx] = "graduate "
    for idx in [18, 76, 184]:
        education[idx] = "UNDERGRADUATE"

    property_area = rng.choice(
        ["Urban", "Semiurban", "Rural"], size=n, p=[0.42, 0.36, 0.22]
    ).tolist()

    # Deliberate ~82% Approved / ~18% Rejected (or vice versa: ~82% No Default / ~18% High Risk)
    risk_score = (
        (700 - credit_score) / 100.0
        + 2.8 * dti
        - 0.25 * np.log1p(annual_income / 10000.0)
        + rng.normal(0, 0.55, size=n)
    )
    threshold = np.quantile(risk_score, 0.82)
    loan_status = ["Rejected" if r > threshold else "Approved" for r in risk_score]

    df = pd.DataFrame(
        {
            "Applicant_ID": applicant_ids,
            "Annual_Income": annual_income,
            "Monthly_Income_Approx": monthly_income,
            "Credit_Score": credit_score,
            "Loan_Amount": loan_amount,
            "Debt_To_Income": dti,
            "Employment_Years": emp_years,
            "Education_Level": education,
            "Property_Area": property_area,
            "Record_Source": ["Web_Portal"] * n,
            "Loan_Status": loan_status,
        }
    )

    # Introduce missing values
    for idx in rng.choice(n, size=18, replace=False):
        df.loc[idx, "Credit_Score"] = np.nan
    for idx in rng.choice(n, size=14, replace=False):
        df.loc[idx, "Employment_Years"] = np.nan
    for idx in rng.choice(n, size=10, replace=False):
        df.loc[idx, "Loan_Amount"] = np.nan
    for idx in [11, 64, 130, 245]:
        df.loc[idx, "Property_Area"] = np.nan

    # Introduce extreme outliers
    df.loc[19, "Annual_Income"] = 1450000.0
    df.loc[87, "Annual_Income"] = 1980000.0
    df.loc[205, "Loan_Amount"] = 850000.0
    df.loc[141, "Credit_Score"] = 999.0

    # Introduce duplicate records
    dups = df.iloc[[7, 42, 113, 198]].copy()
    df = pd.concat([df, dups], ignore_index=True)

    return df


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent / "demo"
    out_dir.mkdir(parents=True, exist_ok=True)
    generate_student_performance().to_csv(out_dir / "student_performance.csv", index=False)
    generate_loan_approval_classification().to_csv(
        out_dir / "loan_approval_classification.csv", index=False
    )
    print("Generated demo datasets in", out_dir)
