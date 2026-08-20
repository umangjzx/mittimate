"""
Stress prediction inference module.

Supports two prediction paths:
1. Rule-based (always available) — uses z-score anomaly detection
2. ML model (available when model artifact exists) — uses Random Forest

The rule-based path is NOT a fallback of last resort; it is a valid
Layer A prediction that should always run. The ML model provides Layer B.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional
import numpy as np

from app.core.config import settings
from app.core.logging import get_logger
from ml.features.temporal_features import classify_stress_from_z_score

logger = get_logger(__name__)

# Lazy-loaded model
_model = None
_model_loaded = False


def _load_model():
    global _model, _model_loaded
    if _model_loaded:
        return _model

    model_path = Path(settings.STRESS_MODEL_PATH)
    if model_path.exists() and not settings.ML_USE_DEMO_PREDICTIONS:
        try:
            import joblib
            _model = joblib.load(model_path)
            logger.info("stress_model_loaded", path=str(model_path))
        except Exception as e:
            logger.warning("stress_model_load_failed", error=str(e))
            _model = None
    else:
        logger.info(
            "stress_model_not_loaded",
            path=str(model_path),
            demo=settings.ML_USE_DEMO_PREDICTIONS,
            note="Using rule-based prediction.",
        )
        _model = None

    _model_loaded = True
    return _model


def get_model():
    """Public accessor for the lazily-loaded ML model (None if unavailable)."""
    return _load_model()


def predict_stress_ml(
    model,
    feature_vector: dict,
    feature_columns: list,
) -> Optional[dict]:
    """
    Layer B: ML (Random Forest) stress classification.

    Missing features are filled with -999 to match the training script's
    convention (ml/training/train_stress_model.py) for deliberately-missing data.
    Returns None if the model cannot produce a prediction.
    """
    try:
        import pandas as pd

        row = {col: feature_vector.get(col, -999) for col in feature_columns}
        # Coerce None -> -999 as well (fillna equivalent for a single row)
        row = {k: (-999 if v is None else v) for k, v in row.items()}
        X = pd.DataFrame([row])[feature_columns]

        predicted_class = str(model.predict(X)[0])
        proba = model.predict_proba(X)[0]
        classes = [str(c) for c in model.classes_]
        confidence = float(max(proba))
        class_probabilities = dict(zip(classes, [float(p) for p in proba]))

        return {
            "stress_class": predicted_class,
            "confidence": round(confidence, 2),
            "prediction_method": "RANDOM_FOREST",
            "class_probabilities": class_probabilities,
        }
    except Exception as e:
        logger.warning("ml_stress_prediction_failed", error=str(e))
        return None


def predict_stress_rule_based(
    ndvi_z_score: Optional[float],
    ndmi_z_score: Optional[float],
    ndre_z_score: Optional[float],
    ndvi_consecutive_declines: int = 0,
    rainfall_anomaly_pct: Optional[float] = None,
) -> dict:
    """
    Layer A: Rule-based stress detection.
    Returns stress class, driver, confidence, and evidence.
    This method is always available and does not require a trained model.
    """
    stress_class = classify_stress_from_z_score(
        ndvi_z_score,
        threshold_mild=settings.ANOMALY_Z_THRESHOLD_MILD,
        threshold_moderate=settings.ANOMALY_Z_THRESHOLD_MODERATE,
        threshold_severe=settings.ANOMALY_Z_THRESHOLD_SEVERE,
    )

    # Driver attribution logic
    driver, confidence = _attribute_driver_rules(
        stress_class=stress_class,
        ndvi_z=ndvi_z_score,
        ndmi_z=ndmi_z_score,
        ndre_z=ndre_z_score,
        ndvi_declines=ndvi_consecutive_declines,
        rainfall_anomaly=rainfall_anomaly_pct,
    )

    # Scale confidence by persistence of anomaly
    if ndvi_consecutive_declines >= 3:
        confidence = min(1.0, confidence + 0.10)
    elif ndvi_consecutive_declines == 0 and stress_class != "HEALTHY":
        confidence = max(0.3, confidence - 0.10)

    return {
        "stress_class": stress_class,
        "stress_driver": driver,
        "confidence": round(confidence, 2),
        "prediction_method": "RULE_BASED",
        "evidence": {
            "ndvi_z_score": ndvi_z_score,
            "ndmi_z_score": ndmi_z_score,
            "ndre_z_score": ndre_z_score,
            "ndvi_consecutive_declines": ndvi_consecutive_declines,
            "rainfall_anomaly_pct": rainfall_anomaly_pct,
        },
    }


def _attribute_driver_rules(
    stress_class: str,
    ndvi_z: Optional[float],
    ndmi_z: Optional[float],
    ndre_z: Optional[float],
    ndvi_declines: int,
    rainfall_anomaly: Optional[float],
) -> tuple[str, float]:
    """
    Infer probable stress driver from index patterns.
    Returns (driver, base_confidence).
    
    IMPORTANT: These are satellite-derived indicators, not field confirmations.
    Results should always be labeled as 'possible' rather than 'confirmed'.
    """
    if stress_class == "HEALTHY":
        return "NONE", 0.90

    # Water stress indicators: NDMI decline + rainfall deficit
    water_evidence = sum([
        ndmi_z is not None and ndmi_z < -1.0,
        rainfall_anomaly is not None and rainfall_anomaly < -15,
    ])

    # Nutrient stress indicators: NDRE decline with relatively stable moisture
    nutrient_evidence = sum([
        ndre_z is not None and ndre_z < -1.0,
        ndmi_z is not None and ndmi_z > -0.5,  # moisture relatively ok
    ])

    # Sudden severe decline may indicate pest/disease
    sudden_decline = (
        ndvi_declines <= 2 and ndvi_z is not None and ndvi_z < -2.0
    )

    if water_evidence >= 2:
        return "WATER_STRESS", 0.72
    elif water_evidence == 1:
        return "WATER_STRESS", 0.55
    elif nutrient_evidence >= 2:
        return "NUTRIENT_STRESS", 0.62
    elif sudden_decline:
        # Note: pest/disease is highly tentative from optical data alone
        return "POSSIBLE_PEST_DISEASE", 0.45
    elif ndvi_z is not None and ndvi_z < -1.5:
        return "GENERAL_VIGOR_DECLINE", 0.52
    else:
        return "UNKNOWN", 0.40


def compute_health_score(
    ndvi_latest: Optional[float],
    ndvi_z_score: Optional[float],
    ndmi_z_score: Optional[float],
    rainfall_anomaly_pct: Optional[float] = None,
) -> Optional[float]:
    """
    Compute a 0–100 health score from vegetation indices.
    
    This is a composite indicator, not a single-source metric.
    Components:
    - NDVI absolute value (40% weight)
    - NDVI z-score (35% weight)
    - NDMI z-score (15% weight)
    - Rainfall context (10% weight)
    """
    score_components = []
    weights = []

    if ndvi_latest is not None:
        # NDVI 0→0 pts, 0.8→100 pts (linear scaling for vegetation range)
        ndvi_score = min(100.0, max(0.0, ndvi_latest / 0.8 * 100))
        score_components.append(ndvi_score)
        weights.append(0.40)

    if ndvi_z_score is not None:
        # Z-score: 0 → 50 pts (neutral), -2 → 0 pts, +2 → 100 pts
        z_score_score = min(100.0, max(0.0, 50 + ndvi_z_score * 25))
        score_components.append(z_score_score)
        weights.append(0.35)

    if ndmi_z_score is not None:
        ndmi_score = min(100.0, max(0.0, 50 + ndmi_z_score * 25))
        score_components.append(ndmi_score)
        weights.append(0.15)

    if rainfall_anomaly_pct is not None:
        rain_score = min(100.0, max(0.0, 50 + rainfall_anomaly_pct * 0.5))
        score_components.append(rain_score)
        weights.append(0.10)

    if not score_components:
        return None

    # Normalize weights to sum to 1
    total_weight = sum(weights)
    normalized = [s * w / total_weight for s, w in zip(score_components, weights)]
    return round(sum(normalized), 1)
