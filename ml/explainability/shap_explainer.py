from __future__ import annotations

from typing import Any

import numpy as np
import shap


def compute_local_shap_explanation(
    model: Any,
    algorithm: str,
    X_row: np.ndarray,
    feature_names: list[str],
    background_X: np.ndarray | None = None,
) -> dict[str, Any]:
    """
    Compute local SHAP feature contributions for a single prediction vector.
    Uses TreeExplainer for tree ensembles and permutation/Kernel fallback for neural/calibrated models.
    """
    row_2d = np.asarray(X_row, dtype=float).reshape(1, -1)
    shap_vals: np.ndarray | None = None
    base_value = 0.5
    method_used = "shap_tree_explainer"

    try:
        if algorithm in ("random_forest", "xgboost", "lightgbm") and hasattr(model, "predict_proba"):
            explainer = shap.TreeExplainer(model)
            raw_shap = explainer.shap_values(row_2d)
            if isinstance(raw_shap, list):
                # Binary classifier returns [class0, class1]
                shap_vals = np.asarray(raw_shap[1][0], dtype=float)
                ev = explainer.expected_value
                base_value = float(ev[1] if isinstance(ev, (list, np.ndarray)) and len(ev) > 1 else ev)
            elif isinstance(raw_shap, np.ndarray) and raw_shap.ndim == 3:
                # Newer SHAP versions return (n_samples, n_features, n_classes)
                shap_vals = np.asarray(raw_shap[0, :, 1], dtype=float)
                ev = explainer.expected_value
                base_value = float(ev[1] if isinstance(ev, (list, np.ndarray)) and len(ev) > 1 else ev)
            else:
                shap_vals = np.asarray(raw_shap[0], dtype=float)
                ev = explainer.expected_value
                base_value = float(ev[0] if isinstance(ev, (list, np.ndarray)) else ev)
        else:
            method_used = "shap_kernel_explainer"
            bg = background_X if background_X is not None else np.zeros((1, row_2d.shape[1]))
            if len(bg) > 25:
                bg = bg[:25]

            def predict_fn(x: np.ndarray) -> np.ndarray:
                if hasattr(model, "predict_proba"):
                    return model.predict_proba(x)[:, 1]
                return model.predict(x)

            explainer = shap.KernelExplainer(predict_fn, bg)
            raw_shap = explainer.shap_values(row_2d, nsamples=60, silent=True)
            shap_vals = np.asarray(raw_shap[0], dtype=float)
            base_value = float(np.asarray(explainer.expected_value).ravel()[0])
    except Exception:
        # Deterministic local finite-difference perturbation fallback if SHAP explainer rejects wrapped model
        method_used = "perturbation_attribution_fallback"
        bg_mean = np.mean(background_X, axis=0) if background_X is not None and len(background_X) > 0 else np.zeros(row_2d.shape[1])

        def _pred_scalar(arr: np.ndarray) -> float:
            if hasattr(model, "predict_proba"):
                return float(model.predict_proba(arr.reshape(1, -1))[0, 1])
            return float(np.asarray(model.predict(arr.reshape(1, -1))).ravel()[0])

        base_value = _pred_scalar(bg_mean)
        full_pred = _pred_scalar(row_2d[0])
        diffs = np.zeros(row_2d.shape[1], dtype=float)
        for j in range(row_2d.shape[1]):
            perturbed = bg_mean.copy()
            perturbed[j] = row_2d[0, j]
            diffs[j] = _pred_scalar(perturbed) - base_value
        total = np.sum(diffs)
        if abs(total) > 1e-8:
            diffs = diffs * ((full_pred - base_value) / total)
        shap_vals = diffs

    contributions = []
    for idx, fname in enumerate(feature_names):
        sv = float(shap_vals[idx])
        contributions.append(
            {
                "feature": fname,
                "value": round(float(row_2d[0, idx]), 4),
                "shap_value": round(sv, 5),
                "importance_abs": round(abs(sv), 5),
                "direction": "increases_risk" if sv >= 0 else "decreases_risk",
            }
        )

    contributions.sort(key=lambda item: item["importance_abs"], reverse=True)
    return {
        "method": method_used,
        "base_value": round(float(base_value), 4),
        "contributions": contributions,
        "disclaimer": (
            "Feature attributions reflect statistical associations learned from training data, "
            "not direct physical causation."
        ),
    }


def build_human_readable_explanation(
    hazard_type: str,
    probability: float,
    risk_category: str,
    confidence: float,
    shap_payload: dict[str, Any],
    data_origin: str,
    limitations: str,
) -> str:
    contributions = shap_payload.get("contributions", [])
    top_pos = [c for c in contributions if c["shap_value"] > 0][:3]
    top_neg = [c for c in contributions if c["shap_value"] < 0][:2]

    pos_text = ", ".join(
        f"{c['feature']}={c['value']} (+{c['shap_value']:.3f})" for c in top_pos
    ) or "no single elevated risk driver"
    neg_text = ", ".join(
        f"{c['feature']}={c['value']} ({c['shap_value']:.3f})" for c in top_neg
    ) or "no strong mitigating drivers"

    return (
        f"Estimated {hazard_type.replace('_', ' ')} risk is {risk_category.upper()} "
        f"(calibrated probability {probability * 100:.1f}%, model confidence {confidence * 100:.1f}%, "
        f"data origin: {data_origin}). "
        f"Primary statistical drivers associated with higher risk: {pos_text}. "
        f"Mitigating factors associated with lower risk: {neg_text}. "
        f"Note: Model attributions measure statistical feature importance, not causal proof. "
        f"Limitations: {limitations}"
    )
