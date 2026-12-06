# GeoSentinel AI — Dataset Card

## Curated Local & Public Datasets

### 1. GeoSentinel Reference Basins (`regions` seed)
- **Coverage**: 15 diverse global river basins, mountain valleys, coastal deltas, and fire-prone regions across Asia, North America, Europe, South America, and Oceania.
- **Attributes**: Verified WGS84 centroid coordinates, bounding boxes, GeoJSON polygons, mean elevation (m), mean slope (deg), land cover class, and population estimates.

### 2. Synthetic Hazard Benchmark Generator (`ml/data_gen/synthetic_benchmarks.py`)
- **Data Origin**: Strictly labeled `synthetic_simulation`.
- **Purpose**: Reproducible, physically grounded non-linear datasets for unit testing, model comparison, calibration, and offline demonstration when large licensed historical archives are unavailable locally.
- **Labeled Satellite Tiles**: 180 synthetic 32×32 RGB patches (`45` per class across `flooded_basin`, `burn_scar`, `landslide_scarp`, `healthy_terrain`) stored with `manifest.csv`.

### 3. Sample GeoTIFF Digital Elevation Raster (`data/sample/sample_himalayan_dem.tif`)
- **Format**: Single-band Float32 GeoTIFF in `EPSG:4326`.
- **Purpose**: Demonstrates `rasterio` raster metadata, CRS, bounds, and elevation summary extraction.

### 4. Free Public Live Feeds (Optional Network Sync)
- **Open-Meteo Forecast & Archive API** (`https://api.open-meteo.com/v1/forecast`): Free public meteorological telemetry (temperature, humidity, surface pressure, wind speed, precipitation) requiring no API key. Tagged `live_observation`.
- **USGS Earthquake Hazards GeoJSON Feed** (`https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson`): Free public M4.5+ seismic event feed requiring no API key. Tagged `live_observation`.
- **NASA FIRMS / Copernicus / OSM Overpass**: Extensible adapters supported without paid keys; missing fields are preserved as `null` rather than invented.
