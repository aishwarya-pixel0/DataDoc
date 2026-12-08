# Backend Modules Technical Reference (Student Study Guide)

This guide explains every major backend service in `backend/app/services/` across 10 structured dimensions for students learning statistical computing and software engineering.

---

## 1. `dataset_service.py` & `history_service.py`
1. **Problem Solved**: Safely ingests heterogeneous CSV/Excel uploads, isolates user sessions with TTL expiration, preserves an immutable original copy, and supports bounded undo/redo.
2. **Underlying Concept**: Copy-on-write state versioning and session-scoped storage isolation.
3. **Formula**: Expiration check: `now - last_accessed > SESSION_TTL_MINUTES`.
4. **Algorithm**: Detects encoding via `charset_normalizer`, sniffs CSV delimiters via `csv.Sniffer` (with character-frequency fallback), validates non-empty schemas, stores `original.pkl` separately, and maintains bounded version snapshots (`v0.pkl`, `v1.pkl`, ...) pruning old versions beyond `MAX_HISTORY_VERSIONS`.
5. **Library Choice**: `pandas`, `openpyxl`, `charset-normalizer` for robust parsing across encodings and multi-sheet workbooks.
6. **Input / Output**: Raw bytes + filename → `DatasetSession` + paginated JSON preview (`20` rows/page).
7. **Implementation Decisions**: Thread-safe `RLock` protects concurrent session mutations; disk-backed pickle snapshots avoid retaining 20 full DataFrames in RAM simultaneously.
8. **Edge Cases**: 0-byte files, header-only files, unnamed/duplicate column headers, expired sessions, exceeding `MAX_UPLOAD_SIZE_MB`.
9. **Complexity**: Upload parsing $O(N \cdot C)$ time; snapshot pruning $O(1)$ per operation.
10. **Independent Testing**: Verified in `test_upload_validation_and_session_isolation` and `test_end_to_end_demo_undo_redo_code_export_and_reports`.

---

## 2. `profiling_service.py`
1. **Problem Solved**: Automatically summarizes dataset shape, memory footprint, inferred semantic types, column statistics, and chart payloads.
2. **Underlying Concept**: Descriptive statistics (location, spread, quartiles, third/fourth moments) and heuristic type inference.
3. **Formulas**: Sample variance $s^2 = \frac{1}{n-1}\sum (x_i - \bar{x})^2$; $\text{IQR} = Q_3 - Q_1$; Fisher-Pearson skewness and excess kurtosis.
4. **Algorithm**: Classifies each column (`numerical`, `boolean`, `datetime`, `categorical`), detects mixed numeric/text object columns, groups case/whitespace-inconsistent categories, and computes histogram bins (`np.histogram`) and sampled box-plot arrays.
5. **Library Choice**: `pandas` + `numpy` for vectorized aggregations.
6. **Input / Output**: `pd.DataFrame` → JSON-safe `summary`, `columns[]`, `missing_distribution[]`.
7. **Implementation Decisions**: Samples up to `1,500` points for box plots to keep JSON payloads responsive on large tables.
8. **Edge Cases**: All-null columns, constant columns (`std == 0`), `inf`/`-inf` values, mixed object strings.
9. **Complexity**: $O(N \cdot C)$ single-pass column scanning.
10. **Independent Testing**: Verified against known synthetic distributions in `test_profiling_known_statistics_and_constant_column`.

---

## 3. `quality_service.py`
1. **Problem Solved**: Provides a transparent, configurable 0–100 structural quality score without misrepresenting it as a guarantee of ML performance.
2. **Underlying Concept**: Multi-dimensional weighted quality assessment (Completeness, Uniqueness, Consistency, Validity).
3. **Formula**: $\text{Score} = \sum_{i \in \text{Evaluated}} \frac{w_i}{\sum_{j \in \text{Evaluated}} w_j} \cdot S_i$.
4. **Algorithm**: Evaluates Completeness from cell null ratio, Uniqueness from exact duplicate ratio, Consistency from constant/empty/mixed-type/inconsistent-category penalties, and Validity from user-defined rules (or marks Validity *Not Evaluated* and re-normalizes remaining weights).
5. **Library Choice**: `pandas` + `numpy` + `profiling_service`.
6. **Input / Output**: `df`, `validation_rules`, `weights` → overall score, dimensions, formula string, prioritized issues list.
7. **Implementation Decisions**: Intentionally excludes valid statistical outliers from penalties.
8. **Edge Cases**: Zero validation rules, zero weights, rule referencing a dropped column.
9. **Complexity**: $O(N \cdot C + R \cdot N)$ where $R$ is number of rules.
10. **Independent Testing**: Verified in `test_quality_not_evaluated_without_rules_and_with_rules`.

---

## 4. `missing_value_service.py`
1. **Problem Solved**: Diagnoses missingness patterns, explains appropriate vs inappropriate treatments, and executes 10 imputation/removal strategies.
2. **Underlying Concept**: Univariate imputation, temporal carry-forward/interpolation, and multivariate $k$-Nearest Neighbors imputation.
3. **Formula**: KNN imputes missing entry $x_{i,j}$ as the distance-weighted or uniform average of the $k$ nearest observed rows in feature space.
4. **Algorithm**: Analyzes skewness, IQR outliers, missing percentage, and `has_temporal_order` to produce rule-based recommendations; runs imputation on a copy and computes before/after mean and std shift.
5. **Library Choice**: `scikit-learn` (`KNNImputer`) + `pandas`.
6. **Input / Output**: `df`, `strategy`, `columns`, parameters → `(new_df, comparison, python_code)`.
7. **Implementation Decisions**: Never auto-applies changes without user confirmation.
8. **Edge Cases**: Applying mean/median/KNN to categorical columns, all-null columns, invalid constant types.
9. **Complexity**: Simple imputers $O(N)$; `KNNImputer` $O(N^2 \cdot C)$ for pairwise distances.
10. **Independent Testing**: Verified in `test_missing_values_and_imputation`.

---

## 5. `duplicate_service.py`
1. **Problem Solved**: Detects exact duplicates, subset-key duplicates, and duplicate identifiers with pre-removal impact previews.
2. **Underlying Concept**: Equivalence-class grouping over full tuples or key subsets.
3. **Algorithm**: Uses `df.duplicated(subset=..., keep=False)` to surface all involved rows, groups up to 40 duplicate clusters for inspection, and flags ID-named columns with repeated values.
4. **Library Choice**: `pandas` hash-based duplicate detection.
5. **Input / Output**: `df`, `subset_columns`, `action` → duplicate groups, impact metrics, deduplicated `df`, Python snippet.
6. **Implementation Decisions**: Explicitly informs users that duplicates may be legitimate repeated measurements.
7. **Edge Cases**: Duplicate groups containing `NaN` (`dropna=False` in `groupby`), invalid row indices.
8. **Complexity**: $O(N \cdot C)$ average hashing time.
9. **Independent Testing**: Verified in `test_duplicate_detection_and_treatment`.

---

## 6. `outlier_service.py`
1. **Problem Solved**: Detects univariate and multivariate anomalies using three complementary algorithms and allows retention, removal, capping, or transformation.
2. **Underlying Concept**: Robust quantile fences (IQR), Gaussian standardized distance (Z-score), and tree path-length isolation (Isolation Forest).
3. **Formulas**: $\text{Lower} = Q_1 - k \cdot \text{IQR}$, $\text{Upper} = Q_3 + k \cdot \text{IQR}$; $Z = \frac{x - \mu}{\sigma}$.
4. **Algorithm**: Computes IQR and Z-score on valid finite values of the target column, fits `IsolationForest` across numerical columns (temporarily median-filled for scoring), and compares overlap across all three methods.
5. **Library Choice**: `scikit-learn` (`IsolationForest`), `numpy`, `pandas`.
6. **Input / Output**: `df`, `column`, method parameters → per-method indices, method agreement counts, scatter/box/histogram payloads.
7. **Implementation Decisions**: Safely skips Z-score division when `std == 0`; samples inliers above 1,200 points while preserving all flagged outliers in scatter plots.
8. **Edge Cases**: Constant columns (`std == 0`), negative values before `log1p`/`sqrt` transforms.
9. **Complexity**: IQR/Z-score $O(N)$; Isolation Forest $O(T \cdot \psi \log \psi + N \cdot T \log \psi)$.
10. **Independent Testing**: Verified in `test_iqr_and_zscore_calculations_and_zero_std_safety`.

---

## 7. `feature_service.py`
1. **Problem Solved**: Surfaces linear/monotonic correlations, multicollinearity, structural feature flaws, target associations, and target leakage warnings.
2. **Underlying Concept**: Pearson $r$, Spearman $\rho$, Correlation Ratio $\eta$, and Cramér's $V$.
3. **Formulas**: Pearson $r = \frac{\text{Cov}(X,Y)}{s_X s_Y}$; Cramér's $V = \sqrt{\frac{\chi^2 / n}{\min(r-1, k-1)}}$.
4. **Algorithm**: Builds correlation matrices for non-constant numerical features, flags pairs exceeding thresholds, computes mixed-type feature-to-target associations, and issues human-review target leakage warnings when $|\text{association}| \ge 0.92$.
5. **Library Choice**: `pandas` + `numpy`.
6. **Edge Cases**: Datasets with $<2$ numerical columns, zero-variance targets, division by zero in $\chi^2$ expected counts.
7. **Complexity**: $O(N \cdot C^2)$ for pairwise correlations.
8. **Independent Testing**: Verified in `test_correlation_and_recommendations`.

---

## 8. `recommendation_engine.py`, `preprocessing_service.py` & `code_generator.py`
1. **Problem Solved**: Translates profiling diagnostics into actionable, explainable suggestions, executes 20 validated transformations with previews, and compiles history into reproducible Python scripts.
2. **Underlying Concept**: Rule-based expert system + composable DataFrame transformation pipeline + AST-safe string code emission (`repr(col)`).
3. **Implementation Decisions**: Recommendation logic is decoupled from API routes and UI; every recommendation tracks `active`/`dismissed`/`applied` state and exposes alternatives and limitations.
4. **Edge Cases**: Negative/zero inputs to `log1p`/`sqrt`, >40 categories in one-hot encoding, filters matching 0 rows.
5. **Independent Testing**: Verified in `test_correlation_and_recommendations`, `test_preprocessing_prerequisites_and_csv_formula_protection`, and `test_end_to_end_demo_undo_redo_code_export_and_reports`.

---

## 9. `class_imbalance_service.py` & `ml_service.py`
1. **Problem Solved**: Diagnoses target imbalance and runs leakage-safe model training and fair baseline/algorithm comparisons.
2. **Underlying Concept**: Train-test isolation, `ColumnTransformer` preprocessing pipelines, cost-sensitive weighting, and training-only SMOTE interpolation.
3. **Formula**: SMOTE generates synthetic point $x_{\text{new}} = x_i + \lambda(x_{\text{nn}} - x_i), \lambda \in [0, 1]$ solely within `X_train`.
4. **Algorithm**: Drops null targets, executes `train_test_split` first, constructs `sklearn.pipeline.Pipeline` (or `imblearn.pipeline.Pipeline` when resampling), trains user pipeline + baseline pipeline + comparison models on the exact same split, and computes classification/regression metrics.
5. **Library Choice**: `scikit-learn` + `imbalanced-learn`.
6. **Edge Cases**: Minority class `< 6` samples (auto-clamps SMOTE `k_neighbors` or warns), binary vs multiclass ROC-AUC, `MAX_ML_ROWS` guard.
7. **Independent Testing**: Verified in `test_class_imbalance_smote_feasibility`, `test_ml_leakage_safe_classification_and_regression`, and `test_leakage_prevention_on_pure_noise_with_scaling_and_smote`.

---

## 10. `report_service.py`
1. **Problem Solved**: Exports sanitized CSVs, Excel workbooks, JSON diagnostic bundles, Python scripts, and formatted multi-section PDF reports with embedded charts.
2. **Library Choice**: `reportlab` + `matplotlib` (`Agg` backend) + `openpyxl`—chosen for pure-Python cross-platform compatibility without native GTK/Cairo dependencies.
3. **Security**: `sanitize_dataframe_for_csv_export()` prefixes `=`, `+`, `-`, `@`, `\t`, `\r` with `'` to prevent spreadsheet formula injection.
4. **Independent Testing**: Verified via `/api/reports/{id}/export/*` assertions in `test_end_to_end_demo_undo_redo_code_export_and_reports`.
