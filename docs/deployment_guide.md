# GeoSentinel AI — Local Deployment Guide

## Prerequisites
- Python 3.11+ (tested on Python 3.13)
- Node.js 20+ and npm 10+
- **No Docker, PostgreSQL, Redis, or paid API keys required.**

## 1. Backend Setup
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

## 2. Bootstrap Database, Sample Datasets & Trained Models
```powershell
.\.venv\Scripts\python.exe scripts\bootstrap_project.py
```
This initializes `data/geosentinel.db`, ingests sample CSV/GeoTIFF/satellite tile datasets, trains and validates ML/DL models, and saves model artifacts into `artifacts/models/`.

## 3. Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## 4. Launch Backend & Frontend Locally
Terminal 1 (FastAPI API on port 8000):
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Terminal 2 (React Vite UI on port 5173):
```powershell
Set-Location frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser and `http://127.0.0.1:8000/docs` for Swagger API docs.

## Default Demo Accounts (Local Development Only)
- **Admin**: `admin` / `Admin@Geo2026!`
- **Analyst**: `analyst` / `Analyst@Geo2026!`
- **Viewer**: `viewer` / `Viewer@Geo2026!`
