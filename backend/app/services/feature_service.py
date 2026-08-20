"""
ML feature vector builder.

Assembles the flat feature dict consumed by ml/inference/stress_predictor.py
(Layer B) from stored SatelliteObservation rows, the field's historical
baseline, and its sowing date. The pure assembly function has no DB/framework
dependencies and is directly unit-testable; FeatureService wires it to the
live database.

Feature set (matches ml/training/train_stress_model.py FEATURE_COLUMNS, plus
a few extras carried for context/debugging):
  Latest index values:  ndvi_latest, gndvi_latest, evi_latest, savi_latest,
                         ndre_latest, ndwi_latest, ndmi_latest,
                         vv_latest, vh_latest, vh_vv_ratio_latest
  Temporal (NDVI):       ndvi_mean, ndvi_std, ndvi_slope, ndvi_change,
                         ndvi_consecutive_declines, ndvi_rolling_mean_3
  Anomaly z-scores:      ndvi_z_score, ndmi_z_score, ndre_z_score
  Environmental:         rainfall_cumulative_mm, rainfall_anomaly_pct,
                         temperature_c, days_since_sowing, growth_stage
"""
from __future__ import annotations

from datetime import date
from typing import Dict, List, Optional
from uuid import UUID

# ---- Graceful logging fallback for unit-test contexts ----
try:
    from app.core.logging import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging as _log
    logger = _log.getLogger(__name__)  # type: ignore[assignment]

from ml.features.temporal_features import build_temporal_features, compute_anomaly_scores

# Indices that only need their most recent non-null value (no temporal trend).
_LATEST_ONLY_INDICES = ["gndvi", "evi", "savi", "ndre", "ndwi", "ndmi", "vv", "vh", "vh_vv_ratio"]

# growth_period (baseline_service._growth_period) -> integer encoding for ML input.
GROWTH_STAGE_ENCODING = {
    "unknown": 0,
    "pre_sowing": 0,
    "early": 1,
    "mid": 2,
    "late": 3,
    "mature": 4,
}


# ---------------------------------------------------------------------------
# Pure helpers — no DB / framework dependencies
# ---------------------------------------------------------------------------

def encode_growth_stage(growth_period: str) -> int:
    return GROWTH_STAGE_ENCODING.get(growth_period, 0)


def latest_non_null(observations: List[dict], key: str) -> Optional[float]:
    """Scan observations (assumed date-ascending) from the end for the last non-null value."""
    for obs in reversed(observations):
        val = obs.get(key)
        if val is not None:
            return val
    return None


def cumulative_rainfall(observations: List[dict]) -> Optional[float]:
    """Sum of rainfall_mm across all supplied observations (None if none recorded)."""
    values = [obs.get("rainfall_mm") for obs in observations if obs.get("rainfall_mm") is not None]
    if not values:
        return None
    return round(sum(values), 2)


def assemble_feature_vector(
    observations: List[dict],
    baseline_stats: Optional[dict] = None,
    sowing_date: Optional[date] = None,
) -> dict:
    """
    Build the flat feature dict from a date-ascending list of observation dicts
    (each with at least 'date' and whichever index/weather keys are available)
    plus optional baseline stats (mean_X/std_X) and the field's sowing date.

    Returns {} if `observations` is empty.
    """
    if not observations:
        return {}

    temporal = build_temporal_features(observations, index="ndvi")

    latest_obs = observations[-1]
    latest_date = latest_obs.get("date")

    current_vals = {
        "ndvi": latest_non_null(observations, "ndvi"),
        "ndmi": latest_non_null(observations, "ndmi"),
        "ndre": latest_non_null(observations, "ndre"),
    }
    z_scores = compute_anomaly_scores(current_vals, baseline_stats or {}, indices=["ndvi", "ndmi", "ndre"])

    days_since_sowing = None
    growth_stage = encode_growth_stage("unknown")
    if sowing_date is not None and latest_date is not None:
        try:
            days_since_sowing = (latest_date - sowing_date).days
        except TypeError:
            days_since_sowing = None
        from app.services.baseline_service import _growth_period
        growth_stage = encode_growth_stage(_growth_period(latest_date, sowing_date))

    features: Dict[str, object] = {
        # NDVI temporal features (already prefixed by build_temporal_features)
        **temporal,
        # Latest values for other indices
        **{f"{idx}_latest": latest_non_null(observations, idx) for idx in _LATEST_ONLY_INDICES},
        # Anomaly z-scores
        **z_scores,
        # Environmental context
        "rainfall_cumulative_mm": cumulative_rainfall(observations),
        "rainfall_anomaly_pct": latest_non_null(observations, "rainfall_anomaly_pct"),
        "temperature_c": latest_non_null(observations, "temperature_c"),
        "days_since_sowing": days_since_sowing,
        "growth_stage": growth_stage,
    }
    return features


# ---------------------------------------------------------------------------
# FeatureService — DB-backed, all model imports are local to methods
# ---------------------------------------------------------------------------

class FeatureService:
    """Builds ML feature vectors for a field from its stored observations."""

    def __init__(self, db) -> None:  # AsyncSession
        self.db = db

    async def build_feature_vector(self, field_id: UUID) -> Optional[dict]:
        from sqlalchemy import select
        from app.models.field import Field
        from app.repositories.satellite_repo import SatelliteRepository
        from app.services.baseline_service import BaselineService

        field_result = await self.db.execute(select(Field).where(Field.id == field_id))
        field = field_result.scalar_one_or_none()
        if not field:
            logger.warning("feature_vector_skip_missing_field field_id=%s", field_id)
            return None

        sat_repo = SatelliteRepository(self.db)
        observations = await sat_repo.get_by_field_and_daterange(
            field_id, date(2000, 1, 1), date.today()
        )
        if not observations:
            logger.info("feature_vector_no_observations field_id=%s", field_id)
            return None

        obs_dicts = [
            {
                "date": obs.observation_date,
                "ndvi": obs.ndvi,
                "gndvi": obs.gndvi,
                "evi": obs.evi,
                "savi": obs.savi,
                "ndre": obs.ndre,
                "ndwi": obs.ndwi,
                "ndmi": obs.ndmi,
                "vv": obs.vv,
                "vh": obs.vh,
                "vh_vv_ratio": obs.vh_vv_ratio,
                "rainfall_mm": obs.rainfall_mm,
                "temperature_c": obs.temperature_c,
                "rainfall_anomaly_pct": obs.rainfall_anomaly_pct,
            }
            for obs in observations
        ]

        latest_date = obs_dicts[-1]["date"]
        baseline_svc = BaselineService(self.db)
        baseline = await baseline_svc.get_baseline_for_observation(
            field_id=field_id,
            observation_date=latest_date,
            sowing_date=field.sowing_date,
            crop=field.crop or "UNKNOWN",
            season=field.season.value if field.season else "UNKNOWN",
        )
        baseline_stats = {}
        if baseline:
            baseline_stats = {
                "mean_ndvi": baseline.mean_ndvi, "std_ndvi": baseline.std_ndvi,
                "mean_ndmi": baseline.mean_ndmi, "std_ndmi": baseline.std_ndmi,
                "mean_ndre": baseline.mean_ndre, "std_ndre": baseline.std_ndre,
            }

        return assemble_feature_vector(
            observations=obs_dicts,
            baseline_stats=baseline_stats,
            sowing_date=field.sowing_date,
        )
