from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, TensorDataset

from ml.evaluation.metrics import assert_no_leakage


SATELLITE_CLASSES = ["flooded_basin", "burn_scar", "landslide_scarp", "healthy_terrain"]


class GeoSatelliteCNN(nn.Module):
    """Lightweight PyTorch CNN for 32x32 RGB/multispectral labeled satellite patch classification."""

    def __init__(self, num_classes: int = 4) -> None:
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 16, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(16, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.AdaptiveAvgPool2d((4, 4)),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(32 * 4 * 4, 64),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(64, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(x))


def _load_image_tensor(path: str | Path) -> np.ndarray:
    with Image.open(path) as img:
        rgb = img.convert("RGB").resize((32, 32))
        arr = np.asarray(rgb, dtype=np.float32) / 255.0
    return np.transpose(arr, (2, 0, 1))


def train_satellite_cnn(
    manifest_path: Path,
    artifacts_dir: Path,
    epochs: int = 12,
    version: str = "v1.0.0",
    random_state: int = 42,
) -> dict[str, Any]:
    """
    Train satellite image CNN strictly when a labeled tile manifest exists.
    Refuses to fabricate metrics if labeled imagery is absent.
    """
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Labeled satellite tile manifest not found at {manifest_path}. "
            "CNN training requires labeled satellite tiles."
        )

    t0 = time.perf_counter()
    torch.manual_seed(random_state)
    df = pd.read_csv(manifest_path)
    if len(df) < 40 or "file_path" not in df.columns or "label_idx" not in df.columns:
        raise ValueError("Satellite manifest must contain >= 40 labeled rows with 'file_path' and 'label_idx'.")

    X = np.stack([_load_image_tensor(p) for p in df["file_path"]], axis=0)
    y = df["label_idx"].astype(int).values
    idx = np.arange(len(df))

    train_val_idx, test_idx = train_test_split(idx, test_size=0.2, stratify=y, random_state=random_state)
    train_idx, val_idx = train_test_split(train_val_idx, test_size=0.2, stratify=y[train_val_idx], random_state=random_state)
    assert_no_leakage(train_idx, val_idx, test_idx)

    model = GeoSatelliteCNN(num_classes=len(SATELLITE_CLASSES))
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=2e-3)

    loader = DataLoader(
        TensorDataset(torch.from_numpy(X[train_idx]), torch.from_numpy(y[train_idx]).long()),
        batch_size=16,
        shuffle=True,
    )

    best_val_acc = -1.0
    best_state = None
    for _ in range(epochs):
        model.train()
        for xb, yb in loader:
            optimizer.zero_grad()
            loss = criterion(model(xb), yb)
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            val_logits = model(torch.from_numpy(X[val_idx]))
            val_preds = torch.argmax(val_logits, dim=1).numpy()
            val_acc = float(accuracy_score(y[val_idx], val_preds))
            if val_acc >= best_val_acc:
                best_val_acc = val_acc
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    model.eval()
    with torch.no_grad():
        test_logits = model(torch.from_numpy(X[test_idx]))
        test_preds = torch.argmax(test_logits, dim=1).numpy()

    acc = float(accuracy_score(y[test_idx], test_preds))
    macro_f1 = float(f1_score(y[test_idx], test_preds, average="macro", zero_division=0))
    cm = confusion_matrix(y[test_idx], test_preds, labels=list(range(len(SATELLITE_CLASSES)))).tolist()

    models_dir = artifacts_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = models_dir / f"satellite_cnn_{version}.pt"
    torch.save({"state_dict": model.state_dict(), "classes": SATELLITE_CLASSES}, ckpt_path)

    return {
        "name": "satellite_cnn",
        "hazard_type": "satellite_cnn",
        "algorithm": "cnn",
        "version": version,
        "dataset_version": "satellite_tiles_v1.0",
        "artifact_path": str(ckpt_path),
        "feature_names": ["rgb_32x32_patch"],
        "hyperparameters": {"epochs": epochs, "input_shape": [3, 32, 32]},
        "split_strategy": "stratified_image_patch_split",
        "train_size": int(len(train_idx)),
        "val_size": int(len(val_idx)),
        "test_size": int(len(test_idx)),
        "metrics": {
            "accuracy": round(acc, 4),
            "macro_f1": round(macro_f1, 4),
            "val_accuracy": round(best_val_acc, 4),
            "sample_count": int(len(test_idx)),
        },
        "confusion_matrix": cm,
        "calibration_data": None,
        "leakage_checks_passed": True,
        "duration_seconds": round(time.perf_counter() - t0, 3),
        "limitations": (
            "Trained on 32x32 synthetic labeled optical patches; real-world Sentinel-2 / Landsat tiles "
            "require domain-specific radiometric calibration and labeled training scenes."
        ),
    }


def classify_satellite_image(ckpt_path: str | Path, image_path: str | Path) -> dict[str, Any]:
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    classes: list[str] = ckpt["classes"]
    model = GeoSatelliteCNN(num_classes=len(classes))
    model.load_state_dict(ckpt["state_dict"])
    model.eval()

    tensor = torch.from_numpy(_load_image_tensor(image_path)).unsqueeze(0)
    with torch.no_grad():
        logits = model(tensor)
        probs = torch.softmax(logits, dim=1).squeeze(0).numpy()

    top_idx = int(np.argmax(probs))
    return {
        "predicted_class": classes[top_idx],
        "confidence": round(float(probs[top_idx]), 4),
        "class_probabilities": {cls: round(float(p), 4) for cls, p in zip(classes, probs)},
        "disclaimer": (
            "Satellite CNN output reflects similarity to labeled training patches and requires "
            "analyst verification before operational decisions."
        ),
    }
