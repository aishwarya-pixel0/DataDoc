# Software Project Management (SPM) Documentation — DataDoctor

## 1. Problem Statement
Students, junior data analysts, and machine learning beginners frequently encounter raw datasets marred by silent quality issues: hidden missing values, duplicate records, inconsistent categorical spelling/whitespace, mixed data types, extreme outliers, high collinearity, and severe class imbalance. Traditional data science workflows rely on fragmented scripts where beginners struggle to choose appropriate cleaning techniques, forget to audit transformation history, and unintentionally introduce train-test data leakage by scaling or resampling before splitting.

## 2. Project Objectives
1. Deliver a unified, local-first web platform that diagnoses dataset structure and quality transparently.
2. Provide an explainable, rule-based recommendation engine backed by statistical evidence, alternatives, and limitations.
3. Support interactive, preview-first preprocessing with bounded undo/redo, original-vs-current comparison, and automatic reproducible Python code generation.
4. Enforce leakage-safe ML experimentation using Scikit-learn `Pipeline` / `ColumnTransformer` and Imbalanced-learn `Pipeline`.
5. Embed an interactive Learning Hub connecting every UI metric and tooltip to mathematical theory and code.

## 3. Software Requirements Specification (SRS)

### 3.1 Functional Requirements
- **FR-1 Dataset Upload & Sessions**: Support `.csv` (delimiter/encoding auto-detection) and `.xlsx` (worksheet selection), max size enforcement, paginated 20-row previews, dataset replacement/deletion, and two bundled demo datasets.
- **FR-2 Dataset Profiling**: Compute dataset-level and column-level statistics (mean, median, mode, variance, std, quartiles, IQR, skewness, kurtosis, frequencies, mixed-type and inconsistent-category detection) and interactive Plotly charts.
- **FR-3 Data Quality Assessment**: Score Completeness, Uniqueness, Consistency, and domain-rule Validity (displaying *Not Evaluated* and normalizing weights when no rules exist) as a clearly labeled heuristic indicator.
- **FR-4 Missing Value Analysis**: Visualize missingness distribution and heatmap; support 10 treatments (mean, median, mode, constant, ffill, bfill, interpolation, KNN, drop rows, drop columns) with statistical reasoning.
- **FR-5 Duplicate Detection**: Detect exact, subset-column, and potential duplicate identifier records with impact preview and keep-first/keep-last/remove-selected/remove-all actions.
- **FR-6 Outlier Detection**: Implement configurable IQR, Z-score (zero-std safe), and Isolation Forest with cross-method comparison and retain/remove/cap/transform actions.
- **FR-7 Feature Analysis**: Compute Pearson and Spearman correlation matrices, multicollinearity alerts, structural feature flags, target relationships, and target leakage warnings.
- **FR-8 Interactive Preprocessing & History**: Support 20 numerical, categorical, and general operations with preview, confirmation, bounded undo/redo, restore original, and Python code generation.
- **FR-9 Class Imbalance & ML Playground**: Analyze target class imbalance; train/compare 6 classifiers and 4 regressors inside leakage-safe pipelines on an isolated held-out test set.
- **FR-10 Reports & Learning Hub**: Export cleaned CSV (formula-safe), XLSX, JSON reports, Python scripts, and PDF reports; provide 14 interactive educational modules.

### 3.2 Non-Functional Requirements
- **NFR-1 Modularity & Maintainability**: Clean separation of API routes, business/statistical services, Pydantic schemas, and React components.
- **NFR-2 Privacy & Local Execution**: Zero external LLM calls or paid APIs; isolated temporary sessions with automatic TTL cleanup.
- **NFR-3 Security**: File-type & size validation, path traversal sanitization, restricted CORS, CSV formula-injection escaping, and no execution of uploaded file content.
- **NFR-4 Performance & Responsiveness**: Sampling for scatter/heatmap visualizations, bounded history snapshots (`MAX_HISTORY_VERSIONS`), and ML row caps (`MAX_ML_ROWS`).
- **NFR-5 Usability & Accessibility**: Light/dark themes, collapsible sidebar, skeleton loaders, toast notifications, and statistical tooltips.

## 4. Feasibility Study
- **Technical Feasibility**: High. Built with mature, open-source Python (`FastAPI`, `Pandas`, `NumPy`, `SciPy`, `Scikit-learn`, `Imbalanced-learn`, `ReportLab`) and TypeScript (`React`, `Vite`, `Plotly.js`, `Tailwind CSS`) stacks.
- **Operational Feasibility**: High. Requires no database server or external API keys; deploys via local virtual environments or a single `docker compose up --build` command.
- **Economic Feasibility**: Zero licensing or API costs; 100% open-source toolchain.

## 5. Work Breakdown Structure (WBS)

```mermaid
flowchart TD
    WBS["DataDoctor Platform"]
    WBS --> P1["1. Foundation & UI Shell"]
    WBS --> P2["2. Dataset & Profiling"]
    WBS --> P3["3. Statistical Diagnosis"]
    WBS --> P4["4. Preprocessing & Codegen"]
    WBS --> P5["5. Imbalance & ML Playground"]
    WBS --> P6["6. Reports, Learning Hub & QA"]

    P1 --> P1A["FastAPI + Config + Serialization"]
    P1 --> P1B["React + Vite + Tailwind + Router"]
    P1 --> P1C["Landing Page & 14-Item Sidebar"]

    P2 --> P2A["CSV/XLSX Upload & Session TTL"]
    P2 --> P2B["Demo Datasets Generator"]
    P2 --> P2C["Profiling Engine & Plotly Charts"]

    P3 --> P3A["Quality Score & Custom Rules"]
    P3 --> P3B["Missing Values & KNN Imputer"]
    P3 --> P3C["Duplicates & Outliers (IQR/Z/IF)"]
    P3 --> P3D["Correlations & Leakage Warnings"]

    P4 --> P4A["Explainable Recommendation Engine"]
    P4 --> P4B["20 Preprocessing Operations"]
    P4 --> P4C["Bounded Undo/Redo & Python Codegen"]

    P5 --> P5A["Class Imbalance & SMOTE Check"]
    P5 --> P5B["Leakage-Safe Sklearn/Imblearn Pipelines"]
    P5 --> P5C["Baseline & Multi-Model Comparison"]

    P6 --> P6A["14-Topic Learning Hub"]
    P6 --> P6B["PDF, CSV, XLSX & JSON Exports"]
    P6 --> P6C["Pytest, Vitest, Docker & Docs"]
```

## 6. Project Schedule: Estimated vs. Actual Progress

> **Note**: In an academic SPM context, estimated baseline schedules span a multi-week semester timeline, whereas actual implementation in this accelerated engineering build completed all 6 phases iteratively with automated verification.

| Phase | Deliverable Scope | Estimated Academic Schedule | Actual Engineering Execution | Status |
| :--- | :--- | :--- | :--- | :--- |
| Phase 1 | Project foundation, layout, landing page | Weeks 1–2 | Completed in Session Iteration 1 | Done |
| Phase 2 | Upload, sessions, demo data, profiling | Weeks 3–4 | Completed in Session Iteration 2 | Done |
| Phase 3 | Quality, missing, duplicates, outliers, features | Weeks 5–7 | Completed in Session Iteration 3 | Done |
| Phase 4 | Recommendations, preprocessing, undo/redo, codegen | Weeks 8–9 | Completed in Session Iteration 4 | Done |
| Phase 5 | Class imbalance, leakage-safe ML Playground | Weeks 10–11 | Completed in Session Iteration 5 | Done |
| Phase 6 | Learning Hub, PDF/exports, tests, Docker, docs | Weeks 12–13 | Completed in Session Iteration 6 | Done |

### Estimated Academic Gantt Chart

```mermaid
flowchart LR
    Ph1["Phase 1: Foundation (W1-W2)"] --> Ph2["Phase 2: Upload & Profiling (W3-W4)"]
    Ph2 --> Ph3["Phase 3: Diagnosis & Quality (W5-W7)"]
    Ph3 --> Ph4["Phase 4: Preprocessing & Codegen (W8-W9)"]
    Ph4 --> Ph5["Phase 5: ML Playground (W10-W11)"]
    Ph5 --> Ph6["Phase 6: Reports, Hub & QA (W12-W13)"]
```

## 7. Risk Register & Mitigation Strategies

| Risk ID | Risk Description | Likelihood | Impact | Mitigation Strategy |
| :--- | :--- | :--- | :--- | :--- |
| R-01 | Data leakage from fitting scalers/SMOTE before splitting | High | High | Enforce `train_test_split` before `ColumnTransformer` + `imblearn.Pipeline` in `ml_service.py` |
| R-02 | `NaN` / `Infinity` crashing JSON serialization | High | Medium | Recursive `sanitize_for_json()` applied across all service responses |
| R-03 | Memory exhaustion from unlimited undo dataset snapshots | Medium | High | Disk-backed `HistoryManager` pruning snapshots beyond `MAX_HISTORY_VERSIONS` |
| R-04 | CSV formula injection (`=`, `+`, `-`, `@`) on export | Medium | High | `sanitize_dataframe_for_csv_export()` escapes formula prefixes on CSV export |
| R-05 | Zero standard deviation or empty columns causing `ZeroDivisionError` | Medium | Medium | Explicit guards (`std == 0`, `non_null.empty`) across profiling and outlier services |
| R-06 | SMOTE crashing when minority class has `< 6` samples | Medium | Medium | Dynamic `k_neighbors` clamping (`min(5, min_count - 1)`) and feasibility warnings |

## 8. System Architecture, Data Flow & Use Case Diagrams

### System Architecture
```mermaid
flowchart LR
    User["User Browser (React + Vite + Plotly.js)"] -->|Axios REST JSON / Multipart| API["FastAPI Router Layer (/api/*)"]
    API --> DS["Dataset & Session Manager"]
    API --> STAT["Statistical & Quality Services (Pandas, NumPy, SciPy)"]
    API --> PREP["Preprocessing, History & Codegen"]
    API --> ML["ML & Imbalance Service (Scikit-learn, Imbalanced-learn)"]
    API --> REP["Report & PDF Generator (ReportLab, Matplotlib, Openpyxl)"]
    DS <--> TMP["Isolated Session Temp Storage (tmp_sessions/<id>)"]
```

### Data Flow Diagram (Level 1)
```mermaid
flowchart TD
    Raw["Uploaded CSV / XLSX or Demo Dataset"] --> Validate["Validate Type, Size, Encoding, Delimiter"]
    Validate --> Orig["Immutable Original Snapshot (original.pkl)"]
    Validate --> Work["Working Dataset (working_df)"]
    Work --> Profile["Profiling, Quality, Missing, Duplicates, Outliers, Features"]
    Profile --> Recs["Explainable Recommendation Engine"]
    Work --> Transform["Preview & Apply Transformations"]
    Transform --> History["Bounded History Stack + Python Code Generator"]
    Work --> Split["ML Playground: train_test_split First"]
    Split --> Pipe["Train-Only Pipeline Fit & Isolated Test Evaluation"]
    History --> Export["Cleaned CSV/XLSX, .py Script, JSON & PDF Reports"]
    Pipe --> Export
```

### Use Case Diagram
```mermaid
flowchart LR
    Actor["Student / Analyst / ML Practitioner"]
    Actor --> UC1["Upload CSV/XLSX or Try Demo"]
    Actor --> UC2["Inspect Profile & Quality Score"]
    Actor --> UC3["Review & Apply Recommendations"]
    Actor --> UC4["Clean Missing, Duplicates & Outliers"]
    Actor --> UC5["Undo/Redo & Export Python Script"]
    Actor --> UC6["Train & Compare Leakage-Safe ML Models"]
    Actor --> UC7["Study Concepts in Learning Hub"]
    Actor --> UC8["Download PDF & Cleaned Dataset"]
```

## 9. Module Descriptions & API Documentation Summary
- **`/api/datasets/*`**: Upload, Excel sheet listing, demo loading, paginated preview (`page_size=20`), original-vs-current comparison, session deletion.
- **`/api/profiling/{session_id}`** & **`/features`**: Dataset/column profiles, Pearson/Spearman matrices, feature flags, target leakage warnings.
- **`/api/quality/{session_id}/*`**: Quality scoring, custom rules, missingness analysis & treatment, duplicate detection & treatment, IQR/Z-score/Isolation Forest outlier detection & treatment.
- **`/api/preprocessing/{session_id}/*`**: Transformation preview/apply, history timeline, undo/redo/restore-original, Python script generation.
- **`/api/recommendations/{session_id}/*`**: Filterable dynamic recommendations, dismiss/revisit/apply.
- **`/api/ml/{session_id}/*`**: Class imbalance diagnostics and leakage-safe model training/comparison.
- **`/api/reports/{session_id}/export/*`**: CSV, Excel, JSON (profiling, quality, history, ML, comprehensive summary), Python script, and PDF report downloads.
Interactive OpenAPI documentation is served automatically at `/docs`.

## 10. Software Testing Strategy & Test Cases
- **Unit Testing (`backend/tests/test_statistical_engine.py`)**: Validates exact mathematical results on synthetic datasets with known mean, median, variance, IQR, Z-score bounds, zero-std safety, missing value imputation, duplicate removal, correlation/multicollinearity, quality weight normalization, prerequisite validation, CSV formula escaping, and session isolation.
- **API & Leakage Integration Testing (`backend/tests/test_api_and_ml.py`)**: Exercises demo loading, profiling, quality scoring, undo/redo, code generation, CSV/XLSX/PDF exports, and leakage-safe ML training (verifying held-out test row count remains unresampled under SMOTE).
- **Frontend Testing (`frontend/tests/app.test.tsx`)**: Verifies Landing Page rendering, mocked API demo workflow navigation to Overview, and interactive Learning Hub topic switching using Vitest + React Testing Library.

## 11. Deployment Guide, Limitations & Future Enhancements
- **Deployment**: Run `docker compose up --build` (exposes Nginx frontend on port `3000` and FastAPI backend on port `8000`) or start backend/frontend locally as documented in `README.md`.
- **Limitations**: In-memory session registry resets on server restart; max upload size defaults to `25 MB` and ML training caps at `50,000` rows; no multi-user database persistence or authentication.
- **Future Enhancements**: Cross-validation hyperparameter grid search, persistent SQLite/PostgreSQL workspace storage, SHAP explainability plots, and time-series forecasting diagnostics.
