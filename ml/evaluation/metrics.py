from __future__ import annotations

from typing import Any, Iterable

import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    root_mean_squared_error,
)


def assert_no_leakage(
    train_indices: Iterable[int],
    val_indices: Iterable[int],
    test_indices: Iterable[int],
) -> bool:
    """Verify strict mutual exclusivity between train, validation, and test splits."""
    s_train = set(train_indices)
    s_val = set(val_indices)
    s_test = set(test_indices)
    if s_train & s_val:
        raise ValueError("Data leakage detected: overlap between train and validation splits.")
    if s_train & s_test:
        raise ValueError("Data leakage detected: overlap between train and test splits.")
    if s_val & s_test:
        raise ValueError("Data leakage detected: overlap between validation and test splits.")
    return True


def evaluate_binary_classifier(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.5,
) -> tuple[dict[str, Any], list[list[int]], dict[str, list[float]]]:
    y_true_arr = np.asarray(y_true, dtype=int)
    y_prob_arr = np.clip(np.asarray(y_prob, dtype=float), 1e-6, 1.0 - 1e-6)
    y_pred = (y_prob_arr >= threshold).astype(int)

    unique_classes = np.unique(y_true_arr)
    roc_auc = float(roc_auc_score(y_true_arr, y_prob_arr)) if len(unique_classes) > 1 else 0.0
    pr_auc = float(average_precision_score(y_true_arr, y_prob_arr)) if len(unique_classes) > 1 else 0.0

    metrics: dict[str, Any] = {
        "accuracy": round(float(accuracy_score(y_true_arr, y_pred)), 4),
        "precision": round(float(precision_score(y_true_arr, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true_arr, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true_arr, y_pred, zero_division=0)), 4),
        "roc_auc": round(roc_auc, 4),
        "pr_auc": round(pr_auc, 4),
        "brier_score": round(float(brier_score_loss(y_true_arr, y_prob_arr)), 4),
        "positive_rate_true": round(float(np.mean(y_true_arr)), 4),
        "positive_rate_pred": round(float(np.mean(y_pred)), 4),
        "sample_count": int(len(y_true_arr)),
    }

    cm = confusion_matrix(y_true_arr, y_pred, labels=[0, 1]).tolist()

    try:
        frac_pos, mean_pred = calibration_curve(y_true_arr, y_prob_arr, n_bins=8, strategy="quantile")
        calibration_data = {
            "mean_predicted_value": [round(float(x), 4) for x in mean_pred],
            "fraction_of_positives": [round(float(x), 4) for x in frac_pos],
        }
    except Exception:
        calibration_data = {"mean_predicted_value": [], "fraction_of_positives": []}

    return metrics, cm, calibration_data


def evaluate_regressor(
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> dict[str, Any]:
    y_true_arr = np.asarray(y_true, dtype=float)
    y_pred_arr = np.asarray(y_pred, dtype=float)

    mae = float(mean_absolute_error(y_true_arr, y_pred_arr))
    rmse = float(root_mean_squared_error(y_true_arr, y_pred_arr))
    r2 = float(r2_score(y_true_arr, y_pred_arr)) if len(y_true_arr) > 1 else 0.0

    # Valid MAPE only on non-near-zero ground truth values
    valid_mask = np.abs(y_true_arr) >= 0.05
    if np.any(valid_mask):
        mape = float(
            np.mean(np.abs((y_true_arr[valid_mask] - y_pred_arr[valid_mask]) / y_true_arr[valid_mask])) * 100.0
        )
    else:
        mape = 0.0

    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "mape_pct": round(mape, 2),
        "r2": round(r2, 4),
        "sample_count": int(len(y_true_arr)),
    }
