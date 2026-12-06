# GeoSentinel AI — System Architecture

## 1. System Overview

GeoSentinel AI is a modular, locally runnable geospatial disaster prediction, risk assessment, anomaly detection, and monitoring platform built strictly on open-source technologies with SQLite persistence (no Docker, PostgreSQL, or Redis required, and no paid API dependencies).

### Core Design Principles
1. **Strict Provenance & Epistemic Honesty**: Every observation, dataset, prediction, and alert carries a `data_origin` (`historical_analysis`, `synthetic_simulation`, `live_observation`) and explicit `confidence`, `freshness`, and `limitations` metadata. Missing live API fields are never silently fabricated.
2. **Leakage-Free Model Governance**: Train/validation/test splits (with temporal ordering for time-series hazards and spatial/stratified separation for susceptibility hazards) are enforced prior to preprocessing, calibration, and SHAP explainer fitting. Unvalidated models cannot be auto-promoted to `production`.
3. **Analytical Notifications Only**: Generated alerts are explicitly tagged as `ANALYTICAL_RISK_NOTIFICATION` and are never presented as government-issued emergency warnings or operational early-warning guarantees.

## 2. High-Level Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Frontend (React + TypeScript + Vite + Tailwind + Leaflet + Recharts)"]
        UI["Command Center (17 Modules + Landing Page)"]
        Map["Geospatial Explorer (Leaflet + Heatmaps + GeoJSON + DBSCAN)"]
        XAI["Explainable AI Panel (SHAP Local & Global Contributions)"]
    end

    subgraph API["FastAPI Backend (/api/v1)"]
        MW["Middleware: Request-ID, Structured Logging, Rate Limiter, CORS"]
        Auth["RBAC Auth (JWT + bcrypt): Admin / Analyst / Viewer"]
        Routers["10 Domain Routers: Disasters, Predictions, Geospatial, Environment, Anomalies, Alerts, Datasets, Models, Analytics, Health"]
    end

    subgraph Engines["Core Intelligence & ML Engines (ml/ & backend/services/)"]
        Ingest["Ingestion Pipeline: CSV, GeoJSON, GeoTIFF, Open-Meteo, USGS, FIRMS, OSM"]
        Geo["Geospatial Engine: GeoPandas, Shapely, PyProj, Rasterio, DBSCAN"]
        Pred["Multi-Hazard Prediction: RF, XGBoost, LightGBM, PyTorch GRU/LSTM, PyTorch CNN"]
        Risk["Risk Scoring & Calibration: Platt/Isotonic Calibration + Threshold Tiers"]
        SHAP["Explainability: TreeExplainer / KernelExplainer + Narrative Generator"]
        Anom["Anomaly Detection: Isolation Forest + Z-Score / IQR Statistical Detector"]
        Alert["Alert Engine: Configurable Rules + Ack/Resolve Workflow + Optional SMTP"]
    end

    subgraph Storage["Local Persistence"]
        DB["SQLite (SQLAlchemy 2.0 + Alembic Migrations)"]
        FS["Artifacts & Data: artifacts/models/*.joblib|.pt, data/datasets/, data/uploads/"]
    end

    Client <-->|REST JSON + JWT| API
    Routers --> Engines
    Ingest --> DB
    Geo --> DB
    Pred --> FS
    Pred --> DB
    Risk --> DB
    SHAP --> Pred
    Anom --> DB
    Alert --> DB
```

## 3. Monorepo Layout

```
├── backend/                # FastAPI application, SQLAlchemy models, routers, services, auth
│   ├── api/v1/             # Versioned REST API endpoints & dependencies
│   ├── core/               # Config, security, logging, rate limiter, exceptions
│   ├── db/                 # SQLAlchemy engine, session, declarative base, seed & migrations
│   ├── models/             # Normalized SQLite ORM tables
│   ├── schemas/            # Pydantic v2 request/response schemas
│   └── services/           # Business logic: ingestion, geospatial, alerts, risk, governance
├── ml/                     # Independent ML/DL pipelines, evaluation, SHAP, anomaly detection
│   ├── pipelines/          # Flood, Landslide, Wildfire, Drought, Extreme Rainfall, Cyclone, Satellite CNN
│   ├── explainability/     # SHAP explainers and human-readable narrative synthesis
│   ├── anomaly/            # Isolation Forest + statistical environmental anomaly detectors
│   ├── evaluation/         # Calibration, metrics (F1/ROC-AUC/PR-AUC/MAE/RMSE), confusion matrix
│   └── data_gen/           # Explicitly labeled synthetic & offline-replay benchmark generators
├── frontend/               # React + TypeScript + Vite + Tailwind CSS + shadcn-style UI
├── data/                   # SQLite DB, sample datasets, GeoJSON boundaries, sample GeoTIFFs
├── artifacts/              # Trained model binaries, evaluation reports, optional MLflow local runs
├── scripts/                # Bootstrap, training, DB seeding, and local launch scripts
├── tests/                  # Pytest unit, integration, ML leakage, and HTTPX API tests
├── notebooks/              # Exploratory reproducibility notebook
└── docs/                   # Architecture, data dictionary, model card, dataset card, API & deploy guides
```

## 4. Hazard Modeling Strategy

| Hazard | Problem Type | Candidate Architectures | Primary Evaluation Metrics |
|---|---|---|---|
| Flood Susceptibility | Binary Classification + Probability Calibration | Random Forest, XGBoost, LightGBM | ROC-AUC, PR-AUC, F1, Brier Score |
| Landslide Susceptibility | Binary Classification + Probability Calibration | Random Forest, XGBoost, LightGBM | ROC-AUC, PR-AUC, F1, Brier Score |
| Wildfire Risk | Multi-factor Classification / Risk Probability | XGBoost, LightGBM, Random Forest | ROC-AUC, PR-AUC, F1, Recall |
| Drought Severity | Multi-step Temporal Index Forecasting (Regression) | PyTorch GRU/LSTM + LightGBM Regressor | MAE, RMSE, MAPE, R² |
| Extreme Rainfall Risk | Temporal & Synoptic Classification / Forecasting | PyTorch LSTM + XGBoost | ROC-AUC, PR-AUC, F1, Precision/Recall |
| Cyclone Exposure | Exposure Severity Scoring (Classification + Regression) | LightGBM, Random Forest, XGBoost | F1, ROC-AUC, MAE (exposure index) |
| Satellite Tile Analysis | Labeled Patch Classification (when labeled tiles exist) | PyTorch Lightweight CNN | Accuracy, Macro-F1, Confusion Matrix |
