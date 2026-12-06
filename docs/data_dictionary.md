# GeoSentinel AI — Data Dictionary

## 1. Core Relational Tables (SQLite)

| Table | Purpose | Key Columns |
|---|---|---|
| `roles` | RBAC role definitions | `id`, `name` (`admin`/`analyst`/`viewer`), `permissions_json` |
| `users` | Authenticated operator accounts | `id`, `username`, `email`, `hashed_password` (bcrypt), `role_id`, `is_active` |
| `regions` | Monitored geographic basins & admin boundaries | `id`, `code`, `name`, `country`, `centroid_lat`, `centroid_lon`, `geometry_geojson`, `elevation_mean_m`, `slope_mean_deg`, `population` |
| `datasets` | Provenance registry for ingested files | `id`, `name`, `version`, `source_type`, `data_origin`, `license`, `format`, `checksum_sha256`, `row_count` |
| `ingestion_jobs` | Audit log of CSV/GeoJSON/GeoTIFF/API runs | `id`, `dataset_id`, `source_name`, `status`, `records_ingested`, `records_rejected`, `validation_summary_json` |
| `environmental_observations` | Time-indexed weather & terrain readings | `id`, `region_id`, `observed_at`, `latitude`, `longitude`, `rainfall_mm`, `rainfall_7d_mm`, `temperature_c`, `humidity_pct`, `wind_speed_kmh`, `pressure_hpa`, `soil_moisture`, `ndvi`, `data_origin`, `provenance_source` |
| `disaster_events` | Historical replay & live USGS hazard events | `id`, `external_id`, `hazard_type`, `title`, `region_id`, `latitude`, `longitude`, `occurred_at`, `severity`, `magnitude_or_intensity`, `affected_population`, `data_origin`, `source_name` |
| `model_versions` | Model governance registry | `id`, `name`, `hazard_type`, `algorithm`, `version`, `status` (`candidate`/`validated`/`production`), `artifact_path`, `metrics_json`, `confusion_matrix_json`, `calibration_data_json`, `limitations` |
| `training_runs` | Reproducible training split & leakage log | `id`, `model_version_id`, `hazard_type`, `algorithm`, `split_strategy`, `train_size`, `val_size`, `test_size`, `leakage_checks_passed`, `duration_seconds` |
| `predictions` | Calibrated risk assessments + SHAP payloads | `id`, `region_id`, `hazard_type`, `model_version_id`, `probability`, `risk_score`, `risk_category`, `confidence`, `data_origin`, `data_freshness`, `shap_explanation_json`, `explanation_text` |
| `anomalies` | Isolation Forest & Z-score/IQR findings | `id`, `region_id`, `observation_id`, `detector_type`, `metric_name`, `observed_value`, `expected_range_json`, `anomaly_score`, `severity`, `is_resolved` |
| `alerts` | Analytical risk notification workflow | `id`, `region_id`, `prediction_id`, `anomaly_id`, `hazard_type`, `severity`, `notice_classification`, `status` (`active`/`acknowledged`/`resolved`), `acknowledged_by`, `resolved_by` |
| `audit_logs` | Security & governance action trail | `id`, `user_id`, `username`, `action`, `resource_type`, `resource_id`, `request_id`, `ip_address`, `status_code` |
| `system_settings` | Configurable thresholds & feed toggles | `id`, `key`, `value_json`, `category`, `updated_by`, `updated_at` |

## 2. Standard `data_origin` Values
- `live_observation`: Retrieved directly from a public live feed (e.g., Open-Meteo, USGS Earthquake GeoJSON) with nulls preserved if upstream fields are absent.
- `historical_analysis`: Offline historical replay or ingested archival CSV/GeoJSON/GeoTIFF records.
- `synthetic_simulation`: Clearly labeled synthetic benchmark datasets or interactive what-if scenario simulations.
