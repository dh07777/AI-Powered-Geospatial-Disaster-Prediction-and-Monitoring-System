# GeoSentinel AI

**AI-Powered Geospatial Disaster Prediction, Risk Assessment, Explainable AI & Monitoring Platform**

GeoSentinel AI is a locally runnable, open-source geospatial intelligence command center built with **FastAPI**, **SQLAlchemy + SQLite**, **Scikit-learn / LightGBM / XGBoost / PyTorch**, **SHAP**, **GeoPandas / Rasterio / PyProj**, and **React + TypeScript + Tailwind CSS + Leaflet + Recharts**.

> **Important Scope & Epistemic Notice:** GeoSentinel AI is an analytical risk assessment and research platform. Every prediction, dataset, and alert clearly tags its `data_origin` (`live_observation`, `historical_analysis`, or `synthetic_simulation`). Generated alerts are explicitly classified as `ANALYTICAL_RISK_NOTIFICATION` and are **not** certified government emergency warnings.

---

## Core Capabilities

- **Multi-Hazard Prediction Engine**: Independent calibrated pipelines for **Flood**, **Landslide**, **Wildfire**, **Drought**, **Extreme Rainfall**, **Cyclone Exposure**, plus **PyTorch Satellite Patch CNN** classification (when labeled tile manifests are provided).
- **Geospatial Intelligence**: Interactive Leaflet risk & event explorer, GeoPandas spatial joins, PyProj WGS84 geodesic proximity search, DBSCAN haversine clustering, and Rasterio GeoTIFF terrain summary extraction.
- **Environmental Ingestion & Provenance**: Schema validation, physical range checking, missing-value preservation (never inventing missing live values), SHA-256 dataset checksums, CSV/GeoJSON/GeoTIFF uploads, and optional free public feeds (Open-Meteo & USGS Earthquake GeoJSON).
- **Explainable AI (SHAP)**: Local feature attributions via `TreeExplainer` / `KernelExplainer`, calibrated confidence scores, coverage summaries, and correlation-vs-causation disclaimers.
- **Anomaly Detection**: Multivariate `IsolationForest` + univariate Z-score/IQR environmental anomaly detection.
- **Model Governance**: Leakage-verified train/val/test separation, held-out test metrics (ROC-AUC, PR-AUC, F1, Brier, MAE, RMSE, MAPE), calibration reliability curves, confusion matrices, and gated manual promotion (`candidate` -> `validated` -> `production`).
- **Security & Reliability**: JWT authentication, bcrypt password hashing, RBAC (`admin`, `analyst`, `viewer`), structured JSON logging with `X-Request-ID`, in-memory rate limiting, upload restrictions, and security audit logs.

---

## Architecture

See [docs/architecture.md](docs/architecture.md) for the full Mermaid architecture diagram and module breakdown.

---

## Project Structure

```
├── backend/         # FastAPI app, SQLAlchemy SQLite ORM, RBAC auth, 10 v1 routers, services
├── frontend/        # React + TypeScript + Vite + Tailwind CSS + Leaflet + Recharts UI (17 modules + Landing)
├── ml/              # Tabular ensembles, PyTorch LSTM/GRU/CNN, SHAP explainer, Isolation Forest, benchmarks
├── data/            # SQLite DB, sample environmental CSV, sample GeoTIFF DEM, satellite patch tiles
├── tests/           # Pytest unit, integration, leakage, geospatial, and HTTPX API tests
├── docs/            # Architecture, data dictionary, model card, dataset card, API & deployment guides
├── scripts/         # Reproducible bootstrap script (DB init, ingestion, model training)
├── artifacts/       # Saved calibrated models (.joblib / .pt) & reports
├── notebooks/       # Reproducible benchmark notebook
├── pyproject.toml
├── .env.example
└── LICENSE
```

---

## Quickstart (Local — No Docker, PostgreSQL, Redis, or Paid Keys Required)

1. **Create virtual environment & install dependencies**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   Copy-Item .env.example .env
   ```

2. **Bootstrap database, sample datasets & trained models**
   ```powershell
   .\.venv\Scripts\python.exe scripts\bootstrap_project.py
   ```

3. **Run automated test suite**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```

4. **Start Backend & Frontend**
   ```powershell
   # Terminal 1
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

   # Terminal 2
   cd frontend
   npm install
   npm run dev
   ```

- Frontend UI: `http://localhost:5173`
- API Docs (Swagger): `http://127.0.0.1:8000/docs`

---

## Documentation Index

- [Architecture](docs/architecture.md)
- [Data Dictionary](docs/data_dictionary.md)
- [Model Card](docs/model_card.md)
- [Dataset Card](docs/dataset_card.md)
- [API Reference](docs/api_reference.md)
- [Deployment Guide](docs/deployment_guide.md)
