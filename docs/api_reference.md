# GeoSentinel AI — REST API Reference (`/api/v1`)

Interactive OpenAPI / Swagger docs are available locally at `http://127.0.0.1:8000/docs`.

## Endpoint Groups

- **Health**:
  - `GET /api/v1/health` — Database connectivity, production/validated model counts, and system disclaimer.
- **Authentication & Audit**:
  - `POST /api/v1/auth/login` — Returns JWT bearer token (`admin`, `analyst`, `viewer`).
  - `GET /api/v1/auth/me` — Current authenticated user profile.
  - `GET /api/v1/auth/audit-logs` — Security audit trail (`admin` only).
- **Disasters**:
  - `GET /api/v1/disasters` — Paginated, filterable, sortable disaster event ledger.
  - `POST /api/v1/disasters` — Create disaster event (`admin`/`analyst`).
  - `GET /api/v1/disasters/{event_id}` — Event detail.
- **Predictions & Explainability**:
  - `GET /api/v1/predictions` — Paginated prediction history.
  - `POST /api/v1/predictions/run` — Execute calibrated hazard inference + SHAP local attributions + optional analytical alert.
  - `POST /api/v1/predictions/scenarios` — Compare multi-scenario sensitivity runs.
  - `GET /api/v1/predictions/{prediction_id}` — Prediction detail.
- **Geospatial Intelligence**:
  - `GET /api/v1/geospatial/regions` — All reference administrative/basin regions with GeoJSON.
  - `GET /api/v1/geospatial/search?lat=&lon=&radius_km=` — PyProj geodesic proximity search.
  - `GET /api/v1/geospatial/clusters?eps_km=&min_samples=` — DBSCAN haversine spatial clustering.
  - `GET /api/v1/geospatial/spatial-join` — GeoPandas point-in-polygon event-to-region join.
  - `GET /api/v1/geospatial/heatmap` — Risk intensity points from predictions.
  - `GET /api/v1/geospatial/rasters` — Rasterio GeoTIFF summary statistics.
  - `GET /api/v1/geospatial/folium-map` — Standalone Folium HTML map view.
- **Environmental Data**:
  - `GET /api/v1/environment/observations` — Paginated environmental observations.
  - `GET /api/v1/environment/summary` — Aggregate meteorological statistics.
  - `POST /api/v1/environment/live/open-meteo` — Fetch live Open-Meteo telemetry.
  - `POST /api/v1/environment/live/usgs-earthquakes` — Sync live USGS seismic feed.
- **Anomaly Detection**:
  - `GET /api/v1/anomalies` — List detected anomalies.
  - `POST /api/v1/anomalies/scan` — Run Isolation Forest + Z-score/IQR scan.
  - `POST /api/v1/anomalies/{id}/resolve` — Mark anomaly resolved.
- **Alert Management**:
  - `GET /api/v1/alerts` — List analytical risk notifications.
  - `GET /api/v1/alerts/meta` — Disclaimer & status counters.
  - `POST /api/v1/alerts/{id}/acknowledge` — Acknowledge alert (`admin`/`analyst`).
  - `POST /api/v1/alerts/{id}/resolve` — Resolve alert (`admin`/`analyst`).
- **Datasets & Ingestion**:
  - `GET /api/v1/datasets` — Registered datasets with SHA-256 checksums.
  - `GET /api/v1/datasets/jobs` — Ingestion job audit trail.
  - `POST /api/v1/datasets/upload` — Upload & validate CSV/GeoJSON/GeoTIFF (`admin`/`analyst`).
- **Model Governance**:
  - `GET /api/v1/models` — Model registry versions.
  - `GET /api/v1/models/training-runs` — Training split & leakage check audit log.
  - `GET /api/v1/models/compare` — Evaluation metrics, calibration curves, confusion matrices.
  - `POST /api/v1/models/train` — Run reproducible training job (`admin`/`analyst`).
  - `POST /api/v1/models/{id}/promote` — Promote validated model to production (`admin` only).
  - `GET /api/v1/models/satellite/samples` — List sample satellite patches.
  - `POST /api/v1/models/satellite/classify` — Classify uploaded or sample patch via PyTorch CNN.
- **Analytics & Settings**:
  - `GET /api/v1/analytics/overview` — Executive dashboard KPIs & distributions.
  - `GET /api/v1/analytics/region-comparison` — Region-wise risk comparison.
  - `GET /api/v1/analytics/settings` — Read system settings.
  - `PUT /api/v1/analytics/settings/{key}` — Update system setting (`admin` only).
