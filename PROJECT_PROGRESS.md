# DataDoctor — Project Progress Log

## Current Status
- **Active Phase**: All Phases (1–6) Completed
- **Last Updated**: 2026-12-08

## Completed Features
- **Phase 1 — Foundation**: FastAPI backend structure (`core`, `schemas`, `services`, `api`, `utils`), Pydantic settings, custom exceptions, NaN/Inf-safe JSON serialization, React + Vite + TypeScript + Tailwind CSS + Plotly.js frontend, collapsible 14-item sidebar, light/dark mode, toast notifications, and Landing Page.
- **Phase 2 — Dataset Management & Profiling**: CSV delimiter/encoding auto-detection, Excel multi-sheet selection, isolated temporary session storage with TTL expiration, original vs working copy separation, paginated 20-row previews, two synthetic demo datasets (`student_performance.csv`, `loan_approval_classification.csv`), and dataset/column profiling with Plotly charts.
- **Phase 3 — Statistical Diagnosis**: Transparent 4-dimension Data Quality Assessment (Completeness, Uniqueness, Consistency, and configurable domain Validity rules with *Not Evaluated* normalization), Missing Value analysis & 10 treatments + rule-based recommendations, Duplicate detection & impact preview, Outlier detection (IQR, Z-score with zero-std safety, Isolation Forest + cross-method comparison), and Feature & Correlation analysis (Pearson/Spearman heatmaps, multicollinearity, target relationships, target leakage warnings).
- **Phase 4 — Intelligent Preprocessing, History & Codegen**: Modular explainable Recommendation Engine with category/severity/status filters, 20 interactive preprocessing operations with preview-before-apply, bounded disk-backed undo/redo/restore-original `HistoryManager`, and automatic reproducible Python script generation.
- **Phase 5 — Class Imbalance & ML Playground**: Categorical class imbalance diagnostics with SMOTE feasibility checks and leakage-safe Scikit-learn / Imbalanced-learn Pipelines (`train_test_split` first, train-only fitting/resampling, baseline vs configured pipeline vs multi-algorithm comparison).
- **Phase 6 — Learning Hub, Reports, Testing & Docs**: 14-topic interactive Learning Hub connected to UI tooltips, cleaned CSV (formula-injection safe) / XLSX / JSON / Python / multi-section PDF report exports, Pytest + Vitest automated test suites, Dockerfiles + `docker-compose.yml`, `README.md`, `LEARNING_GUIDE.md`, SPM documentation, and module guides.

## Pending Features
- None. All acceptance criteria implemented and verified.

## Implementation Decisions
1. **Isolated Server-Side Sessions**: Datasets reside in isolated per-session directories (`tmp_sessions/<session_id>`) with automatic TTL cleanup and zero cross-session exposure.
2. **Memory-Conscious Undo/Redo**: `HistoryManager` persists snapshots on disk up to `MAX_HISTORY_VERSIONS` (default 20) instead of keeping unbounded copies in RAM.
3. **Leakage-Safe ML Pipelines**: Exploratory cleaning is strictly separated from ML Playground, where imputers, scalers, encoders, and resamplers fit solely on `X_train`.
4. **PDF Generation**: ReportLab + Matplotlib (`Agg` backend with writable `MPLCONFIGDIR`) chosen for reliable Windows and Linux container execution.

## Test Results
- **Backend (`pytest -v`)**: 12 passed in 25.60s (`tests/test_statistical_engine.py` + `tests/test_api_and_ml.py` covering statistical correctness, outlier zero-std safety, missing/duplicate treatments, quality normalization, formula-injection escaping, session isolation, undo/redo, PDF/CSV/XLSX export, and leakage-safe ML + SMOTE).
- **Frontend (`npm test`)**: 3 passed (`tests/app.test.tsx` covering Landing Page, demo loading -> Overview navigation, and Learning Hub topic interaction).
- **Frontend Build (`npm run build`)**: `tsc -b && vite build` exited with code 0.

## Known Issues
- Windows sandbox blocks internal `asyncio` loopback `socketpair` used by Starlette's `TestClient`; running `pytest` outside the sandbox (or on normal Windows/Linux hosts) runs all ASGI tests cleanly.
- Vite build emits a chunk size notice because `plotly.js-dist-min` is bundled as a single interactive charting library.
