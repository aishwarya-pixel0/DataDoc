# DataDoctor — Intelligent Dataset Quality Analysis and Preprocessing Platform

**Tagline:** *Diagnose. Clean. Transform. Learn.*

DataDoctor is a full-stack data quality diagnostics, interactive preprocessing, reproducible Python code generation, and leakage-safe machine learning experimentation platform built with **React + TypeScript + Plotly.js** and **FastAPI + Pandas + Scikit-learn + Imbalanced-learn**.

It runs **100% locally** using deterministic statistical and machine learning algorithms—with zero paid APIs or external LLM dependencies.

---

## Key Features

- **Landing Page & Bundled Demo Datasets**: Explore immediately with `student_performance.csv` and `loan_approval_classification.csv` containing deliberate quality issues.
- **Dataset Upload & Session Isolation**: CSV (auto delimiter & encoding detection) and Excel `.xlsx` (multi-sheet selector), paginated previews, separate original vs working dataset snapshots, and automatic TTL cleanup.
- **Dataset Profiling Engine**: Dataset-level and column-level stats (mean, median, mode, variance, std dev, quartiles, IQR, skewness, kurtosis, cardinality, inconsistent category detection, mixed types) with interactive Plotly histograms, box plots, and bar charts.
- **Transparent Data Quality Score**: Evaluates Completeness, Uniqueness, Consistency, and user-defined Validity rules (marked *Not Evaluated* and normalized if no domain rules are defined).
- **Missing Value Analysis**: Missingness heatmap, distribution chart, 10 treatments (mean, median, mode, constant, ffill, bfill, interpolation, KNN, drop rows/columns), before/after comparisons, and rule-based reasoning.
- **Duplicate Record Detection**: Exact, subset-column, and potential duplicate identifier detection with impact previews.
- **Outlier Detection**: Side-by-side comparison of IQR, Z-score (zero-std safe), and Isolation Forest with scatter/box/histogram charts and capping/removal/transform actions.
- **Feature & Correlation Analysis**: Pearson & Spearman heatmaps, multicollinearity warnings, constant/near-constant/high-cardinality/ID/skewed/mixed-type flags, target relationships, and target leakage warnings.
- **Interactive Preprocessing, Undo/Redo & Code Generation**: 20 numerical, categorical, and general operations with preview-before-apply, bounded disk-backed undo/redo history, and downloadable Python scripts.
- **Class Imbalance & ML Playground**: 6 classification and 4 regression algorithms inside leakage-safe `ColumnTransformer` + `Pipeline` / `imblearn.pipeline.Pipeline` (train-only fitting & resampling) with baseline and multi-algorithm comparisons.
- **Reports & Learning Hub**: Download cleaned CSV (with formula-injection protection), XLSX, JSON summaries, Python scripts, and multi-section PDF reports; study 14 interactive statistical & ML topics in the Learning Hub.

---

## Project Architecture

```text
datadoctor/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (upload, profiling, quality, preprocessing, recommendations, ml, reports)
│   │   ├── core/           # Settings & structured exception handlers
│   │   ├── data/demo/      # Bundled synthetic CSV datasets
│   │   ├── schemas/        # Pydantic response schemas
│   │   ├── services/       # Statistical, preprocessing, recommendation, ML & PDF services
│   │   └── utils/          # NaN/Inf JSON sanitization, CSV formula escaping, safe filenames
│   ├── tests/              # Pytest unit & integration tests
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/     # Reusable UI primitives, PlotlyChart, DataTable, CodeViewer, InfoTooltip
│   │   ├── context/        # Global session, theme (light/dark), undo/redo, and toast state
│   │   ├── data/           # Learning Hub educational topic definitions
│   │   ├── layouts/        # Collapsible 14-item sidebar DashboardLayout
│   │   ├── pages/          # Landing page + 14 workspace modules
│   │   ├── services/       # Axios API client
│   │   └── types/          # TypeScript interfaces
│   ├── tests/              # Vitest + Testing Library tests
│   └── Dockerfile
├── docs/
│   ├── spm/                # Software Project Management docs & Mermaid diagrams
│   └── modules/            # Detailed 10-point backend module study guides
├── docker-compose.yml
└── .env.example
```

---

## Installation & Execution

### 1. Environment Configuration
Copy `.env.example` to `.env` if customizing limits or CORS origins:
```bash
cp .env.example .env
```

### 2. Local Development on Windows (PowerShell)

**Backend:**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
API docs available at `http://localhost:8000/docs`.

**Frontend (new terminal):**
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Local Development on Linux / macOS

**Backend:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend (new terminal):**
```bash
cd frontend
npm install
npm run dev
```

### 4. Docker Compose (Production Deployment)

```bash
docker compose up --build
```
- Frontend UI: `http://localhost:3000`
- Backend API & OpenAPI Docs: `http://localhost:8000/docs`

---

## Running Automated Tests

**Backend (Pytest):**
```bash
cd backend
pytest -v
```

**Frontend (Vitest):**
```bash
cd frontend
npm test
```

---

## Documentation Index

- [`LEARNING_GUIDE.md`](LEARNING_GUIDE.md) — Step-by-step study path for students learning full-stack ML engineering
- [`PROJECT_PROGRESS.md`](PROJECT_PROGRESS.md) — Phase milestones, decisions, and test logs
- [`docs/spm/SOFTWARE_PROJECT_MANAGEMENT.md`](docs/spm/SOFTWARE_PROJECT_MANAGEMENT.md) — Complete Software Project Management (SPM) documentation
- [`docs/modules/BACKEND_MODULES_GUIDE.md`](docs/modules/BACKEND_MODULES_GUIDE.md) — 10-point technical deep-dives for every backend service module
