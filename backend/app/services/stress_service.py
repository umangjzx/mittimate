"""
Stress detection service.

Orchestrates the two-layer stress detection pipeline:
  Layer A — rule-based z-score classification (always runs; ml/inference/stress_predictor.py)
  Layer B — ML (Random Forest) classification, used when a trained model
            artifact exists at settings.STRESS_MODEL_PATH. Falls back to
            Layer A with a logged warning when no model is available.

Driver attribution (water/nutrient/pest/vigor/unknown) is always rule-based —
the trained model only predicts stress class, not driver, since driver
attribution requires domain rules the model was not trained to output.

Persists one StressPrediction row per call and raises a deduplicated alert
when stress reaches MODERATE or above, or NDVI has declined for several
consecutive observations.
"""
from __future__ import annotations

from typing import Optional
from uuid import UUID

# ---- Graceful logging fallback for unit-test contexts ----
try:
    from app.core.logging import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging as _log
    logger = _log.getLogger(__name__)  # type: ignore[assignment]


class StressService:
    """Runs Layer A + Layer B stress detection for a field and persists the result."""

    def __init__(self, db) -> None:  # AsyncSession
        self.db = db

    async def predict_and_persist(self, field_id: UUID, is_demo: bool = False) -> Optional[dict]:
        from sqlalchemy import select
        from app.core.config import settings
        from app.models.field import Field
        from app.models.prediction import PredictionMethod, StressClass, StressDriver, StressPrediction
        from app.repositories.satellite_repo import SatelliteRepository
        from app.services.alert_service import AlertService
        from app.services.feature_service import FeatureService
        from ml.explainability.shap_explainer import build_rule_explanation, get_shap_explanation
        from ml.inference.stress_predictor import (
            compute_health_score,
            get_model,
            predict_stress_ml,
            predict_stress_rule_based,
        )
        from ml.training.train_stress_model import FEATURE_COLUMNS

        field_result = await self.db.execute(select(Field).where(Field.id == field_id))
        field = field_result.scalar_one_or_none()
        if not field:
            logger.warning("stress_skip_missing_field field_id=%s", field_id)
            return None

        feature_svc = FeatureService(self.db)
        features = await feature_svc.build_feature_vector(field_id)
        if not features:
            logger.info("stress_skip_no_features field_id=%s", field_id)
            return None

        sat_repo = SatelliteRepository(self.db)
        latest_obs = await sat_repo.get_latest_for_field(field_id)
        if latest_obs is None:
            return None

        ndvi_z = features.get("ndvi_z_score")
        ndmi_z = features.get("ndmi_z_score")
        ndre_z = features.get("ndre_z_score")
        declines = features.get("ndvi_consecutive_declines", 0) or 0

        # ---- Layer A: rule-based (always runs) ----
        prediction = predict_stress_rule_based(
            ndvi_z_score=ndvi_z,
            ndmi_z_score=ndmi_z,
            ndre_z_score=ndre_z,
            ndvi_consecutive_declines=declines,
            rainfall_anomaly_pct=features.get("rainfall_anomaly_pct"),
        )
        feature_importances = None

        # ---- Layer B: ML, when a trained model artifact is available ----
        if not is_demo:
            model = get_model()
            if model is not None:
                ml_result = predict_stress_ml(model, features, FEATURE_COLUMNS)
                if ml_result is not None:
                    prediction = {
                        "stress_class": ml_result["stress_class"],
                        # Driver attribution stays rule-based: the trained model
                        # only classifies stress severity, not likely cause.
                        "stress_driver": prediction["stress_driver"],
                        "confidence": ml_result["confidence"],
                        "prediction_method": "RANDOM_FOREST",
                        "evidence": prediction["evidence"],
                    }
                    feature_importances = get_shap_explanation(model, features, FEATURE_COLUMNS)
            else:
                logger.warning(
                    "stress_model_unavailable_using_rule_based field_id=%s path=%s",
                    field_id, settings.STRESS_MODEL_PATH,
                )

        health_score = compute_health_score(
            ndvi_latest=features.get("ndvi_latest"),
            ndvi_z_score=ndvi_z,
            ndmi_z_score=ndmi_z,
            rainfall_anomaly_pct=features.get("rainfall_anomaly_pct"),
        )

        explanation_structured = build_rule_explanation(
            stress_class=prediction["stress_class"],
            stress_driver=prediction["stress_driver"],
            evidence=prediction["evidence"],
            confidence=prediction["confidence"],
        )
        if is_demo:
            explanation_structured["contextual_note"] = (
                "[DEMO MODE] This assessment uses synthetic data, not real satellite imagery. "
                + (explanation_structured.get("contextual_note") or "")
            ).strip()

        if is_demo:
            model_version = "DEMO-v1.0"
            prediction_method = PredictionMethod.DEMO
        elif prediction["prediction_method"] == "RANDOM_FOREST":
            model_version = "RandomForest-stress_rf_v1"
            prediction_method = PredictionMethod.RANDOM_FOREST
        else:
            model_version = "RULE_BASED_v1.0"
            prediction_method = PredictionMethod.RULE_BASED

        stress_pred = StressPrediction(
            field_id=field_id,
            prediction_date=latest_obs.observation_date,
            stress_class=StressClass[prediction["stress_class"]],
            stress_driver=StressDriver[prediction["stress_driver"]],
            health_score=round(health_score, 1) if health_score is not None else None,
            severity_score=round(100 - health_score, 1) if health_score is not None else None,
            confidence=prediction["confidence"],
            ndvi_z_score=ndvi_z,
            ndmi_z_score=ndmi_z,
            ndre_z_score=ndre_z,
            ndvi_change_pct=features.get("ndvi_change_pct"),
            ndvi_consecutive_declines=declines,
            explanation=(
                f"{'[DEMO] ' if is_demo else ''}{prediction['stress_class']} — {prediction['stress_driver']}"
            ),
            explanation_structured=explanation_structured,
            feature_importances=feature_importances,
            prediction_method=prediction_method,
            model_version=model_version,
            feature_version="FeatureSet_v1.0",
            observation_id=latest_obs.id,
            is_demo=is_demo,
        )
        self.db.add(stress_pred)
        await self.db.flush()

        await self._raise_alerts(
            field_id=field_id,
            stress_class=prediction["stress_class"],
            stress_driver=prediction["stress_driver"],
            confidence=prediction["confidence"],
            health_score=health_score,
            consecutive_declines=declines,
            ndvi_latest=features.get("ndvi_latest"),
        )

        logger.info(
            "stress_prediction_saved field_id=%s stress_class=%s method=%s health_score=%s confidence=%s",
            field_id, prediction["stress_class"], prediction["prediction_method"],
            health_score, prediction["confidence"],
        )

        return {
            "stress_class": prediction["stress_class"],
            "stress_driver": prediction["stress_driver"],
            "health_score": health_score,
            "confidence": prediction["confidence"],
            "prediction_method": prediction["prediction_method"],
        }

    async def _raise_alerts(
        self,
        field_id: UUID,
        stress_class: str,
        stress_driver: str,
        confidence: Optional[float],
        health_score: Optional[float],
        consecutive_declines: int,
        ndvi_latest: Optional[float],
    ) -> None:
        from app.services.alert_service import AlertService

        alert_svc = AlertService(self.db)

        if stress_class in ("MODERATE_STRESS", "SEVERE_STRESS"):
            await alert_svc.alert_stress_detected(
                field_id=field_id,
                stress_class=stress_class,
                stress_driver=stress_driver,
                confidence=confidence,
                health_score=health_score,
            )

        await alert_svc.alert_ndvi_consecutive_decline(
            field_id=field_id,
            consecutive_declines=consecutive_declines,
            ndvi_latest=ndvi_latest,
        )
