from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.preprocessing import StandardScaler
from torch.utils.data import DataLoader, TensorDataset

from ml.data_gen.synthetic_benchmarks import HAZARD_FEATURE_SPECS, generate_hazard_dataset
from ml.evaluation.metrics import assert_no_leakage, evaluate_binary_classifier, evaluate_regressor


class TemporalHazardRNN(nn.Module):
    """PyTorch LSTM / GRU architecture for temporal disaster risk & drought severity forecasting."""

    def __init__(
        self,
        input_dim: int,
        hidden_dim: int = 32,
        num_layers: int = 2,
        rnn_type: str = "lstm",
        is_regression: bool = False,
    ) -> None:
        super().__init__()
        self.rnn_type = rnn_type.lower()
        self.is_regression = is_regression
        rnn_cls = nn.GRU if self.rnn_type == "gru" else nn.LSTM
        self.rnn = rnn_cls(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=0.15 if num_layers > 1 else 0.0,
        )
        self.head = nn.Sequential(
            nn.Linear(hidden_dim, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.rnn(x)
        last_hidden = out[:, -1, :]
        logits = self.head(last_hidden).squeeze(-1)
        if self.is_regression:
            return torch.sigmoid(logits)
        return logits


def _build_sequences(X: np.ndarray, y: np.ndarray, seq_len: int) -> tuple[np.ndarray, np.ndarray]:
    xs, ys = [], []
    for i in range(seq_len, len(X)):
        xs.append(X[i - seq_len : i])
        ys.append(y[i])
    return np.asarray(xs, dtype=np.float32), np.asarray(ys, dtype=np.float32)


def train_temporal_rnn(
    hazard_type: str,
    algorithm: str,
    artifacts_dir: Path,
    df: pd.DataFrame | None = None,
    seq_len: int = 8,
    epochs: int = 18,
    version: str = "v1.0.0",
    dataset_version: str = "benchmark_v1.0",
    random_state: int = 42,
) -> dict[str, Any]:
    """
    Train PyTorch LSTM or GRU on chronological sequences for temporal hazards (drought or extreme_rainfall).
    Strictly fits StandardScaler on training partition only.
    """
    if hazard_type not in ("drought", "extreme_rainfall"):
        raise ValueError("LSTM/GRU temporal forecasting is supported for 'drought' and 'extreme_rainfall'.")
    if algorithm not in ("lstm", "gru"):
        raise ValueError("algorithm must be 'lstm' or 'gru'.")

    t0 = time.perf_counter()
    torch.manual_seed(random_state)
    np.random.seed(random_state)

    if df is None:
        df = generate_hazard_dataset(hazard_type=hazard_type, n_samples=1600, seed=random_state)
    if "observed_at" in df.columns:
        df = df.sort_values("observed_at").reset_index(drop=True)

    feature_names = HAZARD_FEATURE_SPECS[hazard_type]
    is_regression = hazard_type == "drought" and "drought_severity_index" in df.columns
    target_col = "drought_severity_index" if is_regression else "target"

    X_raw = df[feature_names].astype(float).values
    y_raw = df[target_col].astype(float).values

    n = len(df)
    train_end = int(n * 0.65)
    val_end = int(n * 0.80)
    assert_no_leakage(range(0, train_end), range(train_end, val_end), range(val_end, n))

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_raw[:train_end])
    X_val_scaled = scaler.transform(X_raw[train_end:val_end])
    X_test_scaled = scaler.transform(X_raw[val_end:])

    X_train_seq, y_train_seq = _build_sequences(X_train_scaled, y_raw[:train_end], seq_len)
    X_val_seq, y_val_seq = _build_sequences(X_val_scaled, y_raw[train_end:val_end], seq_len)
    X_test_seq, y_test_seq = _build_sequences(X_test_scaled, y_raw[val_end:], seq_len)

    model = TemporalHazardRNN(
        input_dim=len(feature_names),
        hidden_dim=32,
        num_layers=2,
        rnn_type=algorithm,
        is_regression=is_regression,
    )
    criterion = nn.MSELoss() if is_regression else nn.BCEWithLogitsLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)

    train_loader = DataLoader(
        TensorDataset(torch.from_numpy(X_train_seq), torch.from_numpy(y_train_seq)),
        batch_size=32,
        shuffle=False,
    )

    best_val_loss = float("inf")
    best_state = None
    for _ in range(epochs):
        model.train()
        for xb, yb in train_loader:
            optimizer.zero_grad()
            preds = model(xb)
            loss = criterion(preds, yb)
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            val_preds = model(torch.from_numpy(X_val_seq))
            val_loss = float(criterion(val_preds, torch.from_numpy(y_val_seq)).item())
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    model.eval()
    with torch.no_grad():
        test_out = model(torch.from_numpy(X_test_seq)).numpy()

    cm = None
    cal_data = None
    if is_regression:
        metrics = evaluate_regressor(y_test_seq, test_out)
        # Also provide thresholded severe-drought classification view for risk comparison
        cls_metrics, cm, cal_data = evaluate_binary_classifier((y_test_seq >= 0.58).astype(int), test_out)
        metrics["roc_auc"] = cls_metrics["roc_auc"]
        metrics["f1"] = cls_metrics["f1"]
    else:
        test_probs = 1.0 / (1.0 + np.exp(-np.clip(test_out, -20.0, 20.0)))
        metrics, cm, cal_data = evaluate_binary_classifier(y_test_seq.astype(int), test_probs)

    models_dir = artifacts_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = models_dir / f"{hazard_type}_{algorithm}_{version}.pt"
    torch.save(
        {
            "state_dict": model.state_dict(),
            "input_dim": len(feature_names),
            "hidden_dim": 32,
            "num_layers": 2,
            "rnn_type": algorithm,
            "is_regression": is_regression,
            "seq_len": seq_len,
            "feature_names": feature_names,
            "scaler_mean": scaler.mean_.tolist(),
            "scaler_scale": scaler.scale_.tolist(),
        },
        ckpt_path,
    )

    duration = round(time.perf_counter() - t0, 3)
    return {
        "name": f"{hazard_type}_{algorithm}",
        "hazard_type": hazard_type,
        "algorithm": algorithm,
        "version": version,
        "dataset_version": dataset_version,
        "artifact_path": str(ckpt_path),
        "feature_names": feature_names,
        "hyperparameters": {"seq_len": seq_len, "epochs": epochs, "hidden_dim": 32, "num_layers": 2},
        "split_strategy": "chronological_sequence_split",
        "train_size": int(len(X_train_seq)),
        "val_size": int(len(X_val_seq)),
        "test_size": int(len(X_test_seq)),
        "metrics": metrics,
        "confusion_matrix": cm,
        "calibration_data": cal_data,
        "leakage_checks_passed": True,
        "duration_seconds": duration,
        "limitations": (
            f"PyTorch {algorithm.upper()} trained on chronological sequence windows (seq_len={seq_len}) "
            f"from {dataset_version}. Requires sequential station/grid continuity at inference."
        ),
    }


def predict_temporal_rnn(ckpt_path: str | Path, features_dict: dict[str, float]) -> tuple[float, float, dict[str, Any]]:
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    feature_names: list[str] = ckpt["feature_names"]
    mean = np.asarray(ckpt["scaler_mean"], dtype=np.float32)
    scale = np.asarray(ckpt["scaler_scale"], dtype=np.float32)
    seq_len: int = int(ckpt["seq_len"])

    vec = np.array(
        [float(features_dict[f]) if (f in features_dict and features_dict[f] is not None) else float(mean[i]) for i, f in enumerate(feature_names)],
        dtype=np.float32,
    )
    scaled = (vec - mean) / np.where(scale == 0, 1.0, scale)
    seq = np.tile(scaled, (seq_len, 1))[None, :, :]

    model = TemporalHazardRNN(
        input_dim=ckpt["input_dim"],
        hidden_dim=ckpt["hidden_dim"],
        num_layers=ckpt["num_layers"],
        rnn_type=ckpt["rnn_type"],
        is_regression=ckpt["is_regression"],
    )
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    with torch.no_grad():
        out = float(model(torch.from_numpy(seq)).item())

    prob = out if ckpt["is_regression"] else float(1.0 / (1.0 + np.exp(-np.clip(out, -20.0, 20.0))))
    provided_count = sum(1 for f in feature_names if f in features_dict and features_dict[f] is not None)
    confidence = float(np.clip(0.55 + 0.35 * abs(prob - 0.5) * 2.0, 0.4, 0.93) * (0.75 + 0.25 * provided_count / len(feature_names)))
    resolved = {fname: round(float(vec[i]), 4) for i, fname in enumerate(feature_names)}
    return prob, round(confidence, 4), {"resolved_features": resolved, "seq_len": seq_len}
