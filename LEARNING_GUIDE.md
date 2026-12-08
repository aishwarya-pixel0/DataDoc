# DataDoctor Learning Guide for Students

Welcome! This guide helps college students learning data science, machine learning, and full-stack software engineering study the DataDoctor codebase in a structured order.

---

## 1. Recommended Codebase Reading Order

1. **Configuration & Safety Utilities**
   - `backend/app/core/config.py` — How `pydantic-settings` reads `.env` variables cleanly.
   - `backend/app/core/exceptions.py` — Custom HTTP exception hierarchy.
   - `backend/app/utils/serialization.py` — Why `NaN`/`Infinity` break standard JSON and how recursive sanitization + CSV formula-injection protection work.
2. **Dataset Session Lifecycle & History**
   - `backend/app/services/dataset_service.py` — Parsing CSV delimiters/encodings, reading Excel sheets, isolating user sessions, and keeping `original_df` separate from `working_df`.
   - `backend/app/services/history_service.py` — Disk-backed bounded undo/redo stack (`MAX_HISTORY_VERSIONS`).
3. **Statistical Analysis Modules**
   - `backend/app/services/profiling_service.py` — Vectorized Pandas/NumPy profiling, skewness, kurtosis, mixed types, and inconsistent categorical spelling detection.
   - `backend/app/services/quality_service.py` — Heuristic scoring and weight normalization when domain rules are absent.
   - `backend/app/services/missing_value_service.py`, `duplicate_service.py`, `outlier_service.py`, `feature_service.py`.
4. **Explainable Rules & Code Generation**
   - `backend/app/services/recommendation_engine.py` — Translating statistical thresholds into transparent recommendations.
   - `backend/app/services/preprocessing_service.py` & `code_generator.py` — Prerequisite checks and compiling user actions into Python code.
5. **Leakage-Safe Machine Learning**
   - `backend/app/services/class_imbalance_service.py` & `ml_service.py` — `train_test_split` first, `ColumnTransformer` + `Pipeline`, and `imblearn.pipeline.Pipeline` for training-only SMOTE.
6. **FastAPI Routes & Frontend Integration**
   - `backend/app/main.py` and `backend/app/api/*.py`
   - `frontend/src/services/api.ts`, `frontend/src/context/AppContext.tsx`, and `frontend/src/pages/*`
7. **Automated Testing & Containerization**
   - `backend/tests/*`, `frontend/tests/*`, `Dockerfile`, `docker-compose.yml`.

---

## 2. Core Technologies Explained

### FastAPI & REST APIs
FastAPI maps Python functions decorated with `@router.get(...)` / `@router.post(...)` to HTTP endpoints. Pydantic models validate incoming JSON payloads automatically (returning HTTP 422 on invalid types) and generate interactive OpenAPI/Swagger docs at `/docs`.

### Pandas & NumPy
NumPy provides contiguous typed C-arrays (`ndarray`) for fast vectorized math (`np.log1p`, `np.sqrt`, histograms). Pandas builds labeled `DataFrame` and `Series` objects on top of NumPy, enabling column-wise statistics (`.quantile()`, `.skew()`, `.corr()`), missing-value masks (`.isna()`), and grouping.

### Scikit-learn & Imbalanced-learn Pipelines
A common beginner mistake is fitting `StandardScaler`, `SimpleImputer`, or `SMOTE` on the **entire dataset** before `train_test_split`. That leaks test-set mean, variance, or synthetic minority neighbors into training!
In `ml_service.py`, we always:
1. Call `train_test_split(X, y, ...)` **first**.
2. Wrap preprocessing inside `ColumnTransformer` + `Pipeline`.
3. Wrap resampling (`SMOTE`, `RandomOverSampler`, `RandomUnderSampler`) inside `imblearn.pipeline.Pipeline`, which automatically applies resampling **only during `.fit(X_train, y_train)`** and skips it during `.predict(X_test)`.

### React, TypeScript & Axios Integration
`frontend/src/services/api.ts` centralizes all HTTP calls via Axios. `AppContext.tsx` holds the active `SessionInfo` (persisted in `localStorage` by `session_id`), color theme (`light`/`dark`), undo/redo actions, and toast alerts. Each page fetches real backend responses whenever `session.session_id` or `session.current_version` changes.

### Docker & Docker Compose
`backend/Dockerfile` packages the FastAPI + Uvicorn server on Python 3.12-slim. `frontend/Dockerfile` compiles the Vite React bundle into static assets and serves them via Nginx, proxying `/api/*` requests directly to the `backend` container over Docker Compose's internal network.
