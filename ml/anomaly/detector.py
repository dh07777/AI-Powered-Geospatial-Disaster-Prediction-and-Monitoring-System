from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

ANOMALY_METRICS = [
    "rainfall_mm",
    "rainfall_7d_mm",
    "temperature_c",
    "humidity_pct",
    "wind_speed_kmh",
    "pressure_hpa",
    "soil_moisture",
]


def _severity_from_z(abs_z: float) -> str:
    if abs_z >= 4.0:
        return "critical"
    if abs_z >= 3.0:
        return "high"
    if abs_z >= 2.3:
        return "moderate"
    return "low"


def detect_environmental_anomalies(
    df: pd.DataFrame,
    contamination: float = 0.08,
    z_threshold: float = 2.5,
) -> list[dict[str, Any]]:
    """
    Detect multivariate anomalies via Isolation Forest and univariate extremes via Robust Z-score / IQR.
    Returns structured anomaly findings without inventing missing values.
    """
    if df.empty or len(df) < 8:
        return []

    available_cols = [c for c in ANOMALY_METRICS if c in df.columns and df[c].notna().sum() >= 6]
    if not available_cols:
        return []

    findings: list[dict[str, Any]] = []

    # 1. Statistical Z-score / IQR check per metric
    stats: dict[str, dict[str, float]] = {}
    for col in available_cols:
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(series) < 6:
            continue
        mean = float(series.mean())
        std = float(series.std(ddof=1)) or 1e-6
        q1 = float(series.quantile(0.25))
        q3 = float(series.quantile(0.75))
        iqr = max(q3 - q1, 1e-6)
        stats[col] = {
            "mean": mean,
            "std": std,
            "q1": q1,
            "q3": q3,
            "lower": q1 - 1.5 * iqr,
            "upper": q3 + 1.5 * iqr,
        }

    # 2. Multivariate Isolation Forest on rows where core features exist (median-imputed strictly inside batch)
    work_df = df[available_cols].copy()
    medians = work_df.median(numeric_only=True)
    work_filled = work_df.fillna(medians)

    iso_labels = np.ones(len(work_filled), dtype=int)
    iso_scores = np.zeros(len(work_filled), dtype=float)
    if len(work_filled) >= 12:
        iso = IsolationForest(
            n_estimators=120,
            contamination=min(max(contamination, 0.01), 0.3),
            random_state=42,
        )
        iso_labels = iso.fit_predict(work_filled.values)
        # decision_function: negative values are more anomalous -> invert to positive anomaly score
        iso_scores = -iso.decision_function(work_filled.values)

    for idx_pos, (row_idx, row) in enumerate(df.iterrows()):
        obs_id = row.get("id")
        region_id = row.get("region_id")
        observed_at = row.get("observed_at")
        data_origin = str(row.get("data_origin", "historical_analysis"))

        # Check univariate statistical deviations
        row_flagged = False
        for col, st in stats.items():
            val = row.get(col)
            if pd.isna(val):
                continue
            fval = float(val)
            z = (fval - st["mean"]) / st["std"]
            if abs(z) >= z_threshold:
                row_flagged = True
                findings.append(
                    {
                        "observation_id": int(obs_id) if pd.notna(obs_id) else None,
                        "region_id": int(region_id) if pd.notna(region_id) else None,
                        "detector_type": "statistical_zscore_iqr",
                        "metric_name": col,
                        "observed_value": round(fval, 4),
                        "expected_range_json": {
                            "mean": round(st["mean"], 3),
                            "lower_iqr": round(st["lower"], 3),
                            "upper_iqr": round(st["upper"], 3),
                        },
                        "anomaly_score": round(abs(z), 4),
                        "severity": _severity_from_z(abs(z)),
                        "data_origin": data_origin,
                        "detected_at": observed_at,
                        "description": (
                            f"Unusual {col.replace('_', ' ')} observed ({fval:.2f}, z={z:+.2f}) "
                            f"outside expected IQR [{st['lower']:.2f}, {st['upper']:.2f}]."
                        ),
                    }
                )

        # Check multivariate Isolation Forest outlier
        if iso_labels[idx_pos] == -1 and not row_flagged:
            # Find which available metric deviated most from its median
            best_col = available_cols[0]
            best_z = 0.0
            for col in available_cols:
                val = row.get(col)
                if pd.notna(val) and col in stats:
                    z = abs((float(val) - stats[col]["mean"]) / stats[col]["std"])
                    if z >= best_z:
                        best_z = z
                        best_col = col
            val_best = float(row.get(best_col)) if pd.notna(row.get(best_col)) else stats[best_col]["mean"]
            score_val = float(iso_scores[idx_pos])
            severity = "high" if score_val > 0.12 else "moderate"
            findings.append(
                {
                    "observation_id": int(obs_id) if pd.notna(obs_id) else None,
                    "region_id": int(region_id) if pd.notna(region_id) else None,
                    "detector_type": "isolation_forest",
                    "metric_name": best_col,
                    "observed_value": round(val_best, 4),
                    "expected_range_json": {
                        "mean": round(stats[best_col]["mean"], 3),
                        "lower_iqr": round(stats[best_col]["lower"], 3),
                        "upper_iqr": round(stats[best_col]["upper"], 3),
                    },
                    "anomaly_score": round(score_val, 4),
                    "severity": severity,
                    "data_origin": data_origin,
                    "detected_at": observed_at,
                    "description": (
                        f"Multivariate environmental anomaly flagged by Isolation Forest "
                        f"(score={score_val:.3f}; primary contributor {best_col}={val_best:.2f})."
                    ),
                }
            )

    return findings
