from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split

from ml.data_gen.synthetic_benchmarks import HAZARD_FEATURE_SPECS, generate_hazard_dataset
from ml.evaluation.metrics import assert_no_leakage, evaluate_binary_classifier


TEMPORAL_HAZARDS = {"drought", "extreme_rainfall"}


def _build_classifier(algorithm: str, random_state: int, hyperparameters: dict[str, Any] | None = None):
    hp = dict(hyperparameters or {})
    if algorithm == "random_forest":
        return RandomForestClassifier(
            n_estimators=int(hp.get("n_estimators", 160)),
            max_depth=int(hp["max_depth"]) if hp.get("max_depth") else 10,
            min_samples_leaf=int(hp.get("min_samples_leaf", 3)),
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
        )
    if algorithm == "xgboost":
        from xgboost import XGBClassifier

        return XGBClassifier(
            n_estimators=int(hp.get("n_estimators", 160)),
            max_depth=int(hp.get("max_depth", 5)),
            learning_rate=float(hp.get("learning_rate", 0.06)),
            subsample=0.85,
            colsample_bytree=0.85,
            eval_metric="logloss",
            random_state=random_state,
            n_jobs=-1,
        )
    if algorithm == "lightgbm":
        return LGBMClassifier(
            n_estimators=int(hp.get("n_estimators", 160)),
            max_depth=int(hp.get("max_depth", 6)),
            learning_rate=float(hp.get("learning_rate", 0.06)),
            subsample=0.85,
            colsample_bytree=0.85,
            random_state=random_state,
            verbose=-1,
            n_jobs=-1,
        )
    raise ValueError(f"Unsupported tabular algorithm: {algorithm}")


def _split_indices(
    df: pd.DataFrame,
    hazard_type: str,
    test_size: float,
    val_size: float,
    random_state: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, str]:
    n = len(df)
    indices = np.arange(n)
    if hazard_type in TEMPORAL_HAZARDS and "observed_at" in df.columns:
        # Strict chronological split for temporal hazards to prevent future leakage
        test_n = max(1, int(round(n * test_size)))
        val_n = max(1, int(round(n * val_size)))
        train_n = n - val_n - test_n
        if train_n < 20:
            raise ValueError("Insufficient samples for chronological train/val/test split.")
        train_idx = indices[:train_n]
        val_idx = indices[train_n : train_n + val_n]
        test_idx = indices[train_n + val_n :]
        strategy = "chronological_temporal_split"
    else:
        y = df["target"].astype(int).values
        train_val_idx, test_idx = train_test_split(
            indices, test_size=test_size, stratify=y, random_state=random_state
        )
        rel_val = val_size / (1.0 - test_size)
        train_idx, val_idx = train_test_split(
            train_val_idx, test_size=rel_val, stratify=y[train_val_idx], random_state=random_state
        )
        strategy = "stratified_train_val_test"

    assert_no_leakage(train_idx, val_idx, test_idx)
    return train_idx, val_idx, test_idx, strategy


def train_tabular_hazard_model(
    hazard_type: str,
    algorithm: str,
    artifacts_dir: Path,
    df: pd.DataFrame | None = None,
    version: str = "v1.0.0",
    dataset_version: str = "benchmark_v1.0",
    test_size: float = 0.2,
    val_size: float = 0.15,
    random_state: int = 42,
    hyperparameters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Train, calibrate (on validation split), and evaluate (on test split) a tabular hazard model.
    Enforces zero data leakage between splits.
    """
    t0 = time.perf_counter()
    if hazard_type not in HAZARD_FEATURE_SPECS:
        raise ValueError(f"Unknown hazard_type: {hazard_type}")

    if df is None:
        df = generate_hazard_dataset(hazard_type=hazard_type, n_samples=1800, seed=random_state)

    if hazard_type in TEMPORAL_HAZARDS and "observed_at" in df.columns:
        df = df.sort_values("observed_at").reset_index(drop=True)

    feature_names = HAZARD_FEATURE_SPECS[hazard_type]
    missing_cols = [c for c in feature_names if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Dataset missing required columns for {hazard_type}: {missing_cols}")

    train_idx, val_idx, test_idx, split_strategy = _split_indices(
        df, hazard_type, test_size=test_size, val_size=val_size, random_state=random_state
    )

    X_all = df[feature_names].astype(float).values
    y_all = df["target"].astype(int).values

    # Fit imputer ONLY on training split
    imputer = SimpleImputer(strategy="median")
    X_train = imputer.fit_transform(X_all[train_idx])
    X_val = imputer.transform(X_all[val_idx])
    X_test = imputer.transform(X_all[test_idx])

    y_train, y_val, y_test = y_all[train_idx], y_all[val_idx], y_all[test_idx]

    clf = _build_classifier(algorithm, random_state=random_state, hyperparameters=hyperparameters)
    clf.fit(X_train, y_train)

    # Fit Platt (logistic) probability calibrator strictly on validation probabilities
    val_raw_prob = np.clip(clf.predict_proba(X_val)[:, 1], 1e-6, 1.0 - 1e-6)
    val_logits = np.log(val_raw_prob / (1.0 - val_raw_prob)).reshape(-1, 1)
    calibrator = LogisticRegression(C=1.0, solver="lbfgs")
    calibrator.fit(val_logits, y_val)

    # Evaluate calibrated probabilities on held-out test set
    test_raw_prob = np.clip(clf.predict_proba(X_test)[:, 1], 1e-6, 1.0 - 1e-6)
    test_logits = np.log(test_raw_prob / (1.0 - test_raw_prob)).reshape(-1, 1)
    test_cal_prob = calibrator.predict_proba(test_logits)[:, 1]

    test_metrics, cm, calibration_data = evaluate_binary_classifier(y_test, test_cal_prob)
    val_metrics, _, _ = evaluate_binary_classifier(
        y_val, calibrator.predict_proba(val_logits)[:, 1]
    )

    models_dir = artifacts_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    bundle_name = f"{hazard_type}_{algorithm}_{version}.joblib"
    bundle_path = models_dir / bundle_name

    # Save small background sample from train ONLY for SHAP KernelExplainer fallback
    bg_sample = X_train[: min(40, len(X_train))]
    feature_medians = {
        fname: round(float(val), 4) for fname, val in zip(feature_names, imputer.statistics_)
    }
    feature_ranges = {
        fname: {
            "min": round(float(np.min(X_train[:, idx])), 4),
            "max": round(float(np.max(X_train[:, idx])), 4),
        }
        for idx, fname in enumerate(feature_names)
    }

    bundle = {
        "hazard_type": hazard_type,
        "algorithm": algorithm,
        "version": version,
        "model": clf,
        "imputer": imputer,
        "calibrator": calibrator,
        "feature_names": feature_names,
        "feature_medians": feature_medians,
        "feature_ranges": feature_ranges,
        "background_X": bg_sample,
        "dataset_version": dataset_version,
    }
    joblib.dump(bundle, bundle_path)

    duration = round(time.perf_counter() - t0, 3)
    data_origin = str(df["data_origin"].iloc[0]) if "data_origin" in df.columns else "unknown"
    limitations = (
        f"Trained on {data_origin} dataset ({dataset_version}) with {len(df)} records. "
        "Performance on unseen geographic basins requires external regional validation; "
        "not certified as an operational government early-warning system."
    )

    return {
        "name": f"{hazard_type}_{algorithm}",
        "hazard_type": hazard_type,
        "algorithm": algorithm,
        "version": version,
        "dataset_version": dataset_version,
        "artifact_path": str(bundle_path),
        "feature_names": feature_names,
        "hyperparameters": hyperparameters or {},
        "split_strategy": split_strategy,
        "train_size": int(len(train_idx)),
        "val_size": int(len(val_idx)),
        "test_size": int(len(test_idx)),
        "metrics": {**test_metrics, "val_roc_auc": val_metrics["roc_auc"], "val_f1": val_metrics["f1"]},
        "confusion_matrix": cm,
        "calibration_data": calibration_data,
        "leakage_checks_passed": True,
        "duration_seconds": duration,
        "limitations": limitations,
    }


def predict_tabular_bundle(
    bundle_path: str | Path,
    features_dict: dict[str, float],
) -> tuple[float, float, np.ndarray, dict[str, Any]]:
    """Run calibrated inference on a saved tabular model bundle."""
    bundle = joblib.load(bundle_path)
    feature_names: list[str] = bundle["feature_names"]
    medians: dict[str, float] = bundle["feature_medians"]
    ranges: dict[str, dict[str, float]] = bundle.get("feature_ranges", {})

    # Track how many inputs were explicitly supplied vs fallback median
    provided_count = sum(1 for f in feature_names if f in features_dict and features_dict[f] is not None)
    coverage_ratio = provided_count / max(1, len(feature_names))

    row_raw = np.array(
        [[float(features_dict[f]) if (f in features_dict and features_dict[f] is not None) else np.nan for f in feature_names]],
        dtype=float,
    )
    X_imp = bundle["imputer"].transform(row_raw)
    raw_prob = float(np.clip(bundle["model"].predict_proba(X_imp)[0, 1], 1e-6, 1.0 - 1e-6))
    logit = np.array([[np.log(raw_prob / (1.0 - raw_prob))]])
    cal_prob = float(bundle["calibrator"].predict_proba(logit)[0, 1])

    # Confidence reflects model decisiveness penalized by missing-feature coverage & out-of-range inputs
    oob_count = 0
    for idx, fname in enumerate(feature_names):
        if fname in ranges:
            lo, hi = ranges[fname]["min"], ranges[fname]["max"]
            val = X_imp[0, idx]
            if val < lo or val > hi:
                oob_count += 1
    decisiveness = abs(cal_prob - 0.5) * 2.0
    confidence = float(
        np.clip(0.55 + 0.35 * decisiveness, 0.35, 0.96)
        * (0.75 + 0.25 * coverage_ratio)
        * max(0.7, 1.0 - 0.08 * oob_count)
    )

    resolved_features = {fname: round(float(X_imp[0, idx]), 4) for idx, fname in enumerate(feature_names)}
    meta = {
        "resolved_features": resolved_features,
        "provided_count": provided_count,
        "total_features": len(feature_names),
        "out_of_range_count": oob_count,
        "medians_used": [f for f in feature_names if f not in features_dict or features_dict[f] is None],
    }
    return cal_prob, round(confidence, 4), X_imp[0], {**bundle, **meta}
