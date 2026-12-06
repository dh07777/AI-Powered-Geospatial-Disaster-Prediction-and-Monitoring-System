# GeoSentinel AI — Model Card

## Overview
GeoSentinel AI operates independent hazard-specific predictive pipelines rather than a single monolithic classifier. Every model undergoes strict train/validation/test separation (`assert_no_leakage`), validation-split Platt probability calibration (`LogisticRegression` over model log-odds for tabular classifiers), and held-out test evaluation before registration.

## Hazard Pipelines
1. **Flood Susceptibility (`flood`)**:
   - Features: `rainfall_mm`, `rainfall_7d_mm`, `elevation_m`, `slope_deg`, `river_distance_m`, `soil_moisture`, `ndvi`, `impervious_surface_pct`, `drainage_density`.
   - Candidate Models: Random Forest, LightGBM, XGBoost.
2. **Landslide Susceptibility (`landslide`)**:
   - Features: `slope_deg`, `elevation_m`, `rainfall_7d_mm`, `soil_moisture`, `ndvi`, `fault_distance_m`, `lithology_instability`, `aspect_sin`.
   - Candidate Models: Random Forest, LightGBM, XGBoost.
3. **Wildfire Risk (`wildfire`)**:
   - Features: `temperature_c`, `humidity_pct`, `wind_speed_kmh`, `ndvi`, `rainfall_30d_mm`, `slope_deg`, `fuel_moisture_pct`, `vpd_kpa`.
   - Candidate Models: LightGBM, XGBoost, Random Forest.
4. **Drought Severity (`drought`)**:
   - Features: `rainfall_30d_mm`, `temperature_c`, `soil_moisture`, `ndvi`, `evapotranspiration_mm`, `humidity_pct`, `spi_lag1`.
   - Candidate Models: PyTorch LSTM/GRU (chronological sequence regression + thresholded classification), LightGBM.
5. **Extreme Rainfall Risk (`extreme_rainfall`)**:
   - Features: `pressure_hpa`, `humidity_pct`, `temperature_c`, `wind_speed_kmh`, `moisture_flux`, `cape_j_kg`, `rainfall_24h_lag1`.
   - Candidate Models: PyTorch GRU/LSTM, LightGBM, XGBoost.
6. **Cyclone Exposure (`cyclone`)**:
   - Features: `sea_surface_temp_c`, `pressure_hpa`, `wind_speed_kmh`, `coastal_distance_km`, `elevation_m`, `population_density`, `storm_surge_potential`.
   - Candidate Models: LightGBM, Random Forest, XGBoost.
7. **Satellite Patch Classification (`satellite_cnn`)**:
   - Architecture: PyTorch `GeoSatelliteCNN` (2 convolutional blocks + adaptive pooling + MLP head) trained only when labeled 32×32 optical patch manifests are present (`flooded_basin`, `burn_scar`, `landslide_scarp`, `healthy_terrain`).

## Explainability & Limitations
- Tree ensembles use exact `shap.TreeExplainer` attributions; non-tree/neural models use `shap.KernelExplainer` or deterministic local sensitivity attribution.
- Attributions quantify **statistical association** learned from training distributions, **never physical causation**.
- Models trained on synthetic benchmarks require external regional validation against historical basin inventories before any operational deployment.
- GeoSentinel AI is **not** certified as a government early-warning system.
