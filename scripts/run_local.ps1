# Launch GeoSentinel AI Backend & Frontend locally (Windows PowerShell)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Error "Virtual environment .venv not found. Run setup first."
}

if (-not (Test-Path "data\geosentinel.db")) {
    Write-Host "Bootstrapping GeoSentinel AI database, datasets, and models..."
    & .\.venv\Scripts\python.exe scripts\bootstrap_project.py
}

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..."
$BackendJob = Start-Process -FilePath ".\.venv\Scripts\python.exe" -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000" -PassThru

Write-Host "Starting React Vite frontend on http://localhost:5173 ..."
Set-Location "$Root\frontend"
try {
    node node_modules/vite/bin/vite.js
} finally {
    if ($BackendJob -and !$BackendJob.HasExited) {
        Stop-Process -Id $BackendJob.Id -Force
    }
}
