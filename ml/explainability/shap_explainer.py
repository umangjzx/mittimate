"""
SHAP-based model explainability for the stress detection model.

Only runs when a real trained model is loaded.
For rule-based predictions, structured explanations are built manually.
"""
from __future__ import annotations

from typing import Optional
import numpy as np


def get_shap_explanation(
    model,  # fitted sklearn Pipeline
    feature_vector: dict,
    feature_names: list,
    class_names: Optional[list] = None,
) -> Optional[dict]:
    """
    Compute SHAP values for a single prediction.
    
    Returns:
        dict of {feature_name: shap_value} sorted by |shap_value| descending.
        None if SHAP cannot be computed.
    """
    try:
        import shap
        import pandas as pd

        X = pd.DataFrame([feature_vector])[feature_names]
        rf = model.named_steps.get("rf") or model.named_steps.get("clf")
        if rf is None:
            return None

        explainer = shap.TreeExplainer(rf)
        # Transform features through pipeline preprocessors
        preprocessor_steps = [
            (name, step) for name, step in model.steps if name != list(model.named_steps.keys())[-1]
        ]
        X_transformed = X.copy()
        for _, step in preprocessor_steps:
            X_transformed = step.transform(X_transformed)

        shap_values = explainer.shap_values(X_transformed)

        # For multi-class, use the predicted class
        predicted_class_idx = np.argmax(
            [np.abs(sv).sum() for sv in shap_values]
        )
        class_shap = shap_values[predicted_class_idx][0]

        result = {}
        for i, name in enumerate(feature_names):
            if i < len(class_shap):
                result[name] = float(class_shap[i])

        # Sort by absolute importance
        return dict(
            sorted(result.items(), key=lambda x: abs(x[1]), reverse=True)
        )
    except Exception as e:
        return None


def build_rule_explanation(
    stress_class: str,
    stress_driver: str,
    evidence: dict,
    confidence: float,
) -> dict:
    """
    Build a structured human-readable explanation for rule-based predictions.
    """
    evidence_points = []

    ndvi_z = evidence.get("ndvi_z_score")
    if ndvi_z is not None:
        evidence_points.append({
            "indicator": "NDVI z-score",
            "value": round(ndvi_z, 2),
            "deviation": f"{abs(ndvi_z):.1f} standard deviations {'below' if ndvi_z < 0 else 'above'} historical mean",
            "interpretation": (
                "Vegetation density significantly below historical baseline."
                if ndvi_z < -1.5 else
                "Vegetation density slightly below historical baseline."
                if ndvi_z < -0.5 else
                "Vegetation density within expected historical range."
            ),
            "weight": "PRIMARY",
        })

    ndmi_z = evidence.get("ndmi_z_score")
    if ndmi_z is not None:
        evidence_points.append({
            "indicator": "NDMI z-score",
            "value": round(ndmi_z, 2),
            "deviation": f"{abs(ndmi_z):.1f} SD {'below' if ndmi_z < 0 else 'above'} historical",
            "interpretation": (
                "Canopy moisture significantly below historical baseline — possible water deficit."
                if ndmi_z < -1.5 else
                "Canopy moisture slightly reduced."
                if ndmi_z < -0.5 else
                "Canopy moisture normal."
            ),
            "weight": "SUPPORTING",
        })

    declines = evidence.get("ndvi_consecutive_declines", 0)
    if declines > 0:
        evidence_points.append({
            "indicator": "NDVI trend",
            "value": declines,
            "deviation": f"{declines} consecutive declining observations",
            "interpretation": (
                f"NDVI has declined in {declines} consecutive observations — persistent stress pattern."
                if declines >= 3 else
                f"NDVI declined in last {declines} observations."
            ),
            "weight": "SUPPORTING",
        })

    rainfall = evidence.get("rainfall_anomaly_pct")
    if rainfall is not None:
        evidence_points.append({
            "indicator": "Rainfall anomaly",
            "value": round(rainfall, 1),
            "deviation": f"{abs(rainfall):.0f}% {'below' if rainfall < 0 else 'above'} seasonal average",
            "interpretation": (
                "Significant rainfall deficit — consistent with water stress."
                if rainfall < -20 else
                "Below-average rainfall."
                if rainfall < -5 else
                "Rainfall near or above seasonal average."
            ),
            "weight": "CONTEXTUAL",
        })

    return {
        "stress_level": stress_class,
        "likely_driver": stress_driver,
        "confidence_pct": round(confidence * 100),
        "main_evidence": evidence_points,
        "contextual_note": (
            "Possible pest/disease pressure should be verified through field inspection. "
            "Satellite imagery cannot distinguish all stress types with certainty."
            if stress_driver == "POSSIBLE_PEST_DISEASE" else None
        ),
        "recommendation_action": (
            "Check irrigation sources and soil moisture." if "WATER" in stress_driver else
            "Consider foliar spray or soil nutrient assessment." if "NUTRIENT" in stress_driver else
            "Inspect field for visible damage or anomalies."
        ),
        "disclaimer": (
            "This is an AI-generated remote-sensing assessment and should be verified "
            "through field inspection or an agronomist before making high-impact agricultural decisions."
        ),
    }
