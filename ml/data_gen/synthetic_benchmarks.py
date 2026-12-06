from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from PIL import Image


HAZARD_FEATURE_SPECS: dict[str, list[str]] = {
    "flood": [
        "rainfall_mm",
        "rainfall_7d_mm",
        "elevation_m",
        "slope_deg",
        "river_distance_m",
        "soil_moisture",
        "ndvi",
        "impervious_surface_pct",
        "drainage_density",
    ],
    "landslide": [
        "slope_deg",
        "elevation_m",
        "rainfall_7d_mm",
        "soil_moisture",
        "ndvi",
        "fault_distance_m",
        "lithology_instability",
        "aspect_sin",
    ],
    "wildfire": [
        "temperature_c",
        "humidity_pct",
        "wind_speed_kmh",
        "ndvi",
        "rainfall_30d_mm",
        "slope_deg",
        "fuel_moisture_pct",
        "vpd_kpa",
    ],
    "drought": [
        "rainfall_30d_mm",
        "temperature_c",
        "soil_moisture",
        "ndvi",
        "evapotranspiration_mm",
        "humidity_pct",
        "spi_lag1",
    ],
    "extreme_rainfall": [
        "pressure_hpa",
        "humidity_pct",
        "temperature_c",
        "wind_speed_kmh",
        "moisture_flux",
        "cape_j_kg",
        "rainfall_24h_lag1",
    ],
    "cyclone": [
        "sea_surface_temp_c",
        "pressure_hpa",
        "wind_speed_kmh",
        "coastal_distance_km",
        "elevation_m",
        "population_density",
        "storm_surge_potential",
    ],
}


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -25.0, 25.0)))


def generate_hazard_dataset(
    hazard_type: str,
    n_samples: int = 1800,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Generate a clearly-labeled synthetic benchmark dataset for training and testing.
    Includes realistic non-linear feature interactions, stochastic noise, and timestamps.
    """
    rng = np.random.default_rng(seed)
    base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
    timestamps = [base_time + timedelta(hours=6 * i) for i in range(n_samples)]
    lats = rng.uniform(-35.0, 45.0, n_samples)
    lons = rng.uniform(-125.0, 145.0, n_samples)

    if hazard_type == "flood":
        rainfall_mm = rng.gamma(2.2, 22.0, n_samples)
        rainfall_7d_mm = rainfall_mm * rng.uniform(1.5, 4.2, n_samples) + rng.normal(15, 8, n_samples).clip(0)
        elevation_m = rng.exponential(180.0, n_samples).clip(1.0, 2200.0)
        slope_deg = rng.exponential(5.5, n_samples).clip(0.1, 35.0)
        river_distance_m = rng.exponential(1800.0, n_samples).clip(10.0, 15000.0)
        soil_moisture = rng.beta(2.5, 2.2, n_samples)
        ndvi = rng.uniform(0.05, 0.85, n_samples)
        impervious_surface_pct = rng.uniform(2.0, 85.0, n_samples)
        drainage_density = rng.uniform(0.3, 4.5, n_samples)

        logit = (
            0.032 * (rainfall_mm - 45.0)
            + 0.015 * (rainfall_7d_mm - 130.0)
            - 0.0045 * elevation_m
            - 0.11 * slope_deg
            - 0.00055 * river_distance_m
            + 2.4 * (soil_moisture - 0.5)
            + 0.018 * impervious_surface_pct
            - 0.9 * ndvi
            + 0.35 * drainage_density
            + rng.normal(0, 0.65, n_samples)
        )
        prob = _sigmoid(logit)
        target = (rng.uniform(0, 1, n_samples) < prob).astype(int)
        df = pd.DataFrame({
            "observed_at": timestamps,
            "latitude": lats,
            "longitude": lons,
            "rainfall_mm": np.round(rainfall_mm, 2),
            "rainfall_7d_mm": np.round(rainfall_7d_mm, 2),
            "elevation_m": np.round(elevation_m, 2),
            "slope_deg": np.round(slope_deg, 2),
            "river_distance_m": np.round(river_distance_m, 2),
            "soil_moisture": np.round(soil_moisture, 4),
            "ndvi": np.round(ndvi, 4),
            "impervious_surface_pct": np.round(impervious_surface_pct, 2),
            "drainage_density": np.round(drainage_density, 3),
            "target": target,
            "data_origin": "synthetic_simulation",
        })

    elif hazard_type == "landslide":
        slope_deg = rng.uniform(4.0, 48.0, n_samples)
        elevation_m = rng.uniform(120.0, 3200.0, n_samples)
        rainfall_7d_mm = rng.gamma(2.5, 48.0, n_samples)
        soil_moisture = rng.beta(2.8, 2.0, n_samples)
        ndvi = rng.uniform(0.05, 0.85, n_samples)
        fault_distance_m = rng.exponential(4500.0, n_samples).clip(50.0, 30000.0)
        lithology_instability = rng.uniform(0.1, 1.0, n_samples)
        aspect_sin = rng.uniform(-1.0, 1.0, n_samples)

        logit = (
            0.13 * (slope_deg - 22.0)
            + 0.012 * (rainfall_7d_mm - 115.0)
            + 2.8 * (soil_moisture - 0.55)
            - 2.1 * (ndvi - 0.35)
            - 0.00018 * fault_distance_m
            + 1.8 * lithology_instability
            + 0.00025 * elevation_m
            + rng.normal(0, 0.7, n_samples)
        )
        prob = _sigmoid(logit)
        target = (rng.uniform(0, 1, n_samples) < prob).astype(int)
        df = pd.DataFrame({
            "observed_at": timestamps,
            "latitude": lats,
            "longitude": lons,
            "slope_deg": np.round(slope_deg, 2),
            "elevation_m": np.round(elevation_m, 2),
            "rainfall_7d_mm": np.round(rainfall_7d_mm, 2),
            "soil_moisture": np.round(soil_moisture, 4),
            "ndvi": np.round(ndvi, 4),
            "fault_distance_m": np.round(fault_distance_m, 2),
            "lithology_instability": np.round(lithology_instability, 3),
            "aspect_sin": np.round(aspect_sin, 3),
            "target": target,
            "data_origin": "synthetic_simulation",
        })

    elif hazard_type == "wildfire":
        temperature_c = rng.normal(28.0, 8.5, n_samples).clip(-2.0, 49.0)
        humidity_pct = rng.uniform(10.0, 92.0, n_samples)
        wind_speed_kmh = rng.gamma(2.4, 9.5, n_samples).clip(1.0, 95.0)
        ndvi = rng.uniform(0.12, 0.85, n_samples)
        rainfall_30d_mm = rng.exponential(45.0, n_samples).clip(0.0, 320.0)
        slope_deg = rng.uniform(0.5, 35.0, n_samples)
        fuel_moisture_pct = (0.38 * humidity_pct + 0.12 * rainfall_30d_mm - 0.28 * temperature_c + rng.normal(8, 4, n_samples)).clip(3.0, 45.0)
        vpd_kpa = np.maximum(0.2, 0.6108 * np.exp(17.27 * temperature_c / (temperature_c + 237.3)) * (1 - humidity_pct / 100.0))

        logit = (
            0.14 * (temperature_c - 27.0)
            - 0.055 * (humidity_pct - 42.0)
            + 0.055 * (wind_speed_kmh - 20.0)
            - 0.025 * (rainfall_30d_mm - 35.0)
            - 0.14 * (fuel_moisture_pct - 15.0)
            + 0.75 * vpd_kpa
            + 0.9 * ndvi
            + 0.03 * slope_deg
            + rng.normal(0, 0.65, n_samples)
        )
        prob = _sigmoid(logit)
        target = (rng.uniform(0, 1, n_samples) < prob).astype(int)
        df = pd.DataFrame({
            "observed_at": timestamps,
            "latitude": lats,
            "longitude": lons,
            "temperature_c": np.round(temperature_c, 2),
            "humidity_pct": np.round(humidity_pct, 2),
            "wind_speed_kmh": np.round(wind_speed_kmh, 2),
            "ndvi": np.round(ndvi, 4),
            "rainfall_30d_mm": np.round(rainfall_30d_mm, 2),
            "slope_deg": np.round(slope_deg, 2),
            "fuel_moisture_pct": np.round(fuel_moisture_pct, 2),
            "vpd_kpa": np.round(vpd_kpa, 3),
            "target": target,
            "data_origin": "synthetic_simulation",
        })

    elif hazard_type == "drought":
        # Temporal sequence friendly dataset (ordered by observed_at)
        t = np.arange(n_samples)
        seasonal_rain = 55.0 + 40.0 * np.sin(2 * np.pi * t / 180.0)
        rainfall_30d_mm = (seasonal_rain + rng.normal(0, 22.0, n_samples)).clip(0.0, 260.0)
        temperature_c = (26.0 - 6.0 * np.sin(2 * np.pi * t / 180.0) + rng.normal(0, 3.5, n_samples)).clip(4.0, 46.0)
        humidity_pct = (58.0 + 18.0 * np.sin(2 * np.pi * t / 180.0) + rng.normal(0, 8.0, n_samples)).clip(10.0, 95.0)
        evapotranspiration_mm = (0.14 * temperature_c + 0.04 * (100 - humidity_pct) + rng.normal(1.2, 0.5, n_samples)).clip(0.5, 12.0)

        soil_moisture = np.zeros(n_samples)
        spi_lag1 = np.zeros(n_samples)
        soil_moisture[0] = 0.42
        spi_lag1[0] = 0.0
        for i in range(1, n_samples):
            soil_moisture[i] = np.clip(
                0.76 * soil_moisture[i - 1] + 0.0022 * rainfall_30d_mm[i] - 0.015 * evapotranspiration_mm[i] + rng.normal(0, 0.025),
                0.04,
                0.92,
            )
            spi_lag1[i] = np.clip(0.65 * spi_lag1[i - 1] + (rainfall_30d_mm[i] - 55.0) / 45.0, -3.0, 3.0)

        ndvi = np.clip(0.15 + 0.65 * soil_moisture + rng.normal(0, 0.05, n_samples), 0.05, 0.90)
        severity_index = np.clip(
            0.55 * (1.0 - soil_moisture)
            + 0.25 * np.clip((35.0 - rainfall_30d_mm) / 35.0, 0.0, 1.0)
            + 0.20 * np.clip((evapotranspiration_mm - 4.0) / 6.0, 0.0, 1.0)
            + rng.normal(0, 0.04, n_samples),
            0.0,
            1.0,
        )
        df = pd.DataFrame({
            "observed_at": timestamps,
            "latitude": lats,
            "longitude": lons,
            "rainfall_30d_mm": np.round(rainfall_30d_mm, 2),
            "temperature_c": np.round(temperature_c, 2),
            "soil_moisture": np.round(soil_moisture, 4),
            "ndvi": np.round(ndvi, 4),
            "evapotranspiration_mm": np.round(evapotranspiration_mm, 2),
            "humidity_pct": np.round(humidity_pct, 2),
            "spi_lag1": np.round(spi_lag1, 3),
            "drought_severity_index": np.round(severity_index, 4),
            "target": (severity_index >= 0.58).astype(int),
            "data_origin": "synthetic_simulation",
        })

    elif hazard_type == "extreme_rainfall":
        pressure_hpa = rng.normal(1008.0, 11.0, n_samples).clip(955.0, 1035.0)
        humidity_pct = rng.uniform(35.0, 99.0, n_samples)
        temperature_c = rng.normal(25.0, 6.5, n_samples).clip(2.0, 42.0)
        wind_speed_kmh = rng.gamma(2.5, 11.0, n_samples).clip(2.0, 110.0)
        moisture_flux = (humidity_pct / 100.0) * wind_speed_kmh * (1.0 + 0.02 * temperature_c)
        cape_j_kg = rng.exponential(850.0, n_samples).clip(0.0, 4500.0)
        rainfall_24h_lag1 = np.zeros(n_samples)
        for i in range(1, n_samples):
            rainfall_24h_lag1[i] = np.clip(0.55 * rainfall_24h_lag1[i - 1] + rng.gamma(1.4, 10.0), 0.0, 260.0)

        logit = (
            -0.11 * (pressure_hpa - 1004.0)
            + 0.065 * (humidity_pct - 72.0)
            + 0.0014 * (cape_j_kg - 900.0)
            + 0.045 * (moisture_flux - 24.0)
            + 0.015 * rainfall_24h_lag1
            + rng.normal(0, 0.65, n_samples)
        )
        prob = _sigmoid(logit)
        target = (rng.uniform(0, 1, n_samples) < prob).astype(int)
        df = pd.DataFrame({
            "observed_at": timestamps,
            "latitude": lats,
            "longitude": lons,
            "pressure_hpa": np.round(pressure_hpa, 2),
            "humidity_pct": np.round(humidity_pct, 2),
            "temperature_c": np.round(temperature_c, 2),
            "wind_speed_kmh": np.round(wind_speed_kmh, 2),
            "moisture_flux": np.round(moisture_flux, 2),
            "cape_j_kg": np.round(cape_j_kg, 1),
            "rainfall_24h_lag1": np.round(rainfall_24h_lag1, 2),
            "target": target,
            "data_origin": "synthetic_simulation",
        })

    elif hazard_type == "cyclone":
        sea_surface_temp_c = rng.normal(27.6, 1.9, n_samples).clip(20.0, 32.5)
        pressure_hpa = rng.normal(996.0, 18.0, n_samples).clip(910.0, 1022.0)
        wind_speed_kmh = np.clip(45.0 + 3.1 * (1010.0 - pressure_hpa) + rng.normal(0, 14.0, n_samples), 15.0, 250.0)
        coastal_distance_km = rng.exponential(55.0, n_samples).clip(0.5, 350.0)
        elevation_m = rng.exponential(35.0, n_samples).clip(0.5, 600.0)
        population_density = rng.lognormal(5.8, 1.3, n_samples).clip(10.0, 25000.0)
        storm_surge_potential = np.clip(
            0.04 * (wind_speed_kmh - 50.0) - 0.02 * coastal_distance_km - 0.03 * elevation_m + rng.normal(1.2, 0.4, n_samples),
            0.0,
            10.0,
        )

        logit = (
            0.45 * (sea_surface_temp_c - 26.5)
            - 0.08 * (pressure_hpa - 990.0)
            + 0.035 * (wind_speed_kmh - 85.0)
            - 0.025 * coastal_distance_km
            - 0.015 * elevation_m
            + 0.45 * storm_surge_potential
            + rng.normal(0, 0.6, n_samples)
        )
        prob = _sigmoid(logit)
        target = (rng.uniform(0, 1, n_samples) < prob).astype(int)
        df = pd.DataFrame({
            "observed_at": timestamps,
            "latitude": lats,
            "longitude": lons,
            "sea_surface_temp_c": np.round(sea_surface_temp_c, 2),
            "pressure_hpa": np.round(pressure_hpa, 2),
            "wind_speed_kmh": np.round(wind_speed_kmh, 2),
            "coastal_distance_km": np.round(coastal_distance_km, 2),
            "elevation_m": np.round(elevation_m, 2),
            "population_density": np.round(population_density, 1),
            "storm_surge_potential": np.round(storm_surge_potential, 2),
            "target": target,
            "data_origin": "synthetic_simulation",
        })
    else:
        raise ValueError(f"Unsupported hazard_type: {hazard_type}")

    return df


def generate_satellite_tile_dataset(output_dir: Path, n_per_class: int = 45, seed: int = 42) -> Path:
    """
    Generate clearly-labeled synthetic 32x32 RGB satellite patch tiles for CNN training & evaluation.
    Classes: flooded_basin, burn_scar, landslide_scarp, healthy_terrain.
    """
    rng = np.random.default_rng(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    classes = ["flooded_basin", "burn_scar", "landslide_scarp", "healthy_terrain"]
    records: list[dict[str, Any]] = []

    for label_idx, cls_name in enumerate(classes):
        cls_dir = output_dir / cls_name
        cls_dir.mkdir(parents=True, exist_ok=True)
        for i in range(n_per_class):
            img = np.zeros((32, 32, 3), dtype=np.float32)
            noise = rng.normal(0, 12.0, (32, 32, 3))
            if cls_name == "flooded_basin":
                # Dominated by turbid blue-cyan water channel patterns
                img[:, :, 0] = 45 + rng.uniform(0, 25)
                img[:, :, 1] = 95 + rng.uniform(0, 35)
                img[:, :, 2] = 165 + rng.uniform(0, 50)
                y0 = rng.integers(6, 20)
                img[y0 : y0 + 8, :, 2] += 35
            elif cls_name == "burn_scar":
                # Charred dark brown/charcoal + hot orange ember flecks
                img[:, :, 0] = 75 + rng.uniform(0, 35)
                img[:, :, 1] = 42 + rng.uniform(0, 20)
                img[:, :, 2] = 35 + rng.uniform(0, 15)
                mask = rng.random((32, 32)) > 0.88
                img[mask, 0] += 95
                img[mask, 1] += 35
            elif cls_name == "landslide_scarp":
                # Exposed bare ochre soil diagonal band across vegetated slope
                img[:, :, 0] = 65
                img[:, :, 1] = 120
                img[:, :, 2] = 55
                for r in range(32):
                    c_start = max(0, min(24, r // 2 + int(rng.integers(-2, 3))))
                    img[r, c_start : c_start + 8, 0] = 175
                    img[r, c_start : c_start + 8, 1] = 135
                    img[r, c_start : c_start + 8, 2] = 90
            else:
                # Healthy green canopy texture
                img[:, :, 0] = 45 + rng.uniform(0, 20)
                img[:, :, 1] = 140 + rng.uniform(0, 50)
                img[:, :, 2] = 55 + rng.uniform(0, 25)

            arr = np.clip(img + noise, 0, 255).astype(np.uint8)
            tile_path = cls_dir / f"{cls_name}_{i:03d}.png"
            Image.fromarray(arr).save(tile_path)
            records.append(
                {
                    "file_path": str(tile_path),
                    "label": cls_name,
                    "label_idx": label_idx,
                    "data_origin": "synthetic_simulation",
                }
            )

    manifest_path = output_dir / "manifest.csv"
    pd.DataFrame(records).to_csv(manifest_path, index=False)
    return manifest_path
