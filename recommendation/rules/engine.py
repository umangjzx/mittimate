"""
Recommendation engine — hybrid rule-based + scoring system.

Stage 1: Filter incompatible crops
Stage 2: Score by agronomic compatibility
Stage 3: Context adaptation (stress, soil, season, region)
Stage 4: Generate ranked recommendations with explanations

Stage 4 ML ranking is deferred to Phase 4 when outcome data is available.

Design note:
  All pure scoring/filtering functions (_score_pair, _filter_pair, etc.) are
  standalone and have zero external dependencies, making them directly unit-testable.
  Database access is isolated inside RecommendationEngine.run() only.
"""
from __future__ import annotations

from typing import List, Optional

# ---- Logging — graceful fallback for standalone/test use ----
try:
    from app.core.logging import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)  # type: ignore[assignment]

# ---- Settings — graceful fallback for standalone/test use ----
try:
    from app.core.config import settings as _settings
    _WEIGHTS_PATH: str = _settings.RECOMMENDATION_WEIGHTS_PATH
except ImportError:
    _WEIGHTS_PATH = "configs/recommendation_weights.yaml"

from recommendation.knowledge_base.agronomic_knowledge_base import (
    KNOWLEDGE_BASE_VERSION,
    get_compatible_pairs,
)

# ============================================================
# Default scoring weights — must sum to 1.0
# Loaded from config file at runtime when available.
# ============================================================
DEFAULT_WEIGHTS = {
    "root_complementarity": 0.20,
    "nitrogen_benefit":     0.20,
    "water_compatibility":  0.15,
    "canopy_compatibility": 0.15,
    "pest_benefit":         0.10,
    "soil_compatibility":   0.10,
    "stress_alignment":     0.10,
}


def _load_weights() -> dict:
    """Load weights from config file if available, otherwise use defaults."""
    try:
        import yaml
        with open(_WEIGHTS_PATH) as f:
            loaded = yaml.safe_load(f)
            return loaded.get("weights", DEFAULT_WEIGHTS)
    except Exception:
        return DEFAULT_WEIGHTS


def _score_pair(pair: dict, weights: dict, stress_driver: Optional[str]) -> float:
    """
    Compute weighted compatibility score for a crop pair.
    Returns a score in [0, 100].
    All inputs are plain dicts — no DB or framework dependencies.
    """
    raw_score = (
        weights.get("root_complementarity", 0) * (pair.get("root_complementarity") or 0)
        + weights.get("nitrogen_benefit",     0) * (pair.get("nitrogen_benefit")     or 0)
        + weights.get("water_compatibility",  0) * (pair.get("water_compatibility")  or 0)
        + weights.get("canopy_compatibility", 0) * (pair.get("canopy_compatibility") or 0)
        + weights.get("pest_benefit",         0) * (pair.get("pest_benefit")         or 0)
        + weights.get("soil_compatibility",   0) * (pair.get("soil_compatibility")   or 0)
    )

    stress_bonus = _compute_stress_alignment(pair, stress_driver)
    raw_score += weights.get("stress_alignment", 0) * stress_bonus

    return round(raw_score * 100, 1)


def _compute_stress_alignment(pair: dict, stress_driver: Optional[str]) -> float:
    """
    Bonus multiplier for crops particularly beneficial under the current stress type.
    Returns 0.0–1.0.
    """
    if not stress_driver or stress_driver in ("NONE", "UNKNOWN"):
        return 0.5
    if stress_driver == "WATER_STRESS":
        return pair.get("drought_tolerance", 0.5)
    if stress_driver == "NUTRIENT_STRESS":
        return pair.get("nitrogen_benefit", 0.5)
    if stress_driver == "POSSIBLE_PEST_DISEASE":
        return pair.get("pest_benefit", 0.5)
    return 0.5


# Rainfall deficit threshold beyond which the water-hungriest companion crops
# are filtered out, and the margin (fraction of annual rainfall) a crop's
# minimum requirement must stay under to still pass.
SEVERE_RAINFALL_DEFICIT_PCT = -30.0
RAINFALL_DEFICIT_SAFETY_MARGIN = 0.4

# suitable_regions entries that describe an irrigation/climate category rather
# than a geographic place name — these are informational and are never matched
# against field.district/state (we have no way to derive them from field data).
_REGION_CATEGORY_TAGS = {"dryland", "irrigated", "flooded", "rainfed", "coastal", "hilly"}


def _filter_pair(
    pair: dict,
    season: Optional[str],
    soil_type: Optional[str],
    is_water_stressed: bool,
    rainfall_anomaly_pct: Optional[float] = None,
    field_annual_rainfall_mm: Optional[float] = None,
    district: Optional[str] = None,
    state: Optional[str] = None,
) -> tuple[bool, Optional[str]]:
    """
    Apply hard agronomic filters to a crop pair.
    Returns (passes: bool, rejection_reason: str | None).
    No DB or framework dependencies.
    """
    # Season filter
    if season and pair.get("suitable_seasons"):
        if season.upper() not in [s.upper() for s in pair["suitable_seasons"]]:
            return False, f"Not suitable for {season} season"

    # Water-demanding under water stress
    if is_water_stressed and (pair.get("water_compatibility") or 1.0) < 0.4:
        return False, "Requires too much water under current water-stressed conditions"

    # Soil type filter
    if soil_type and pair.get("suitable_soil_types"):
        normalized = soil_type.lower().replace(" ", "_")
        if normalized not in [s.lower() for s in pair["suitable_soil_types"]]:
            return False, f"Soil type '{soil_type}' not in compatible soil list"

    # Rainfall deficit filter — under a severe rainfall shortfall, reject
    # companion crops whose minimum requirement exceeds what the field is
    # actually receiving this season.
    min_rainfall = pair.get("min_rainfall_mm")
    if (
        rainfall_anomaly_pct is not None
        and rainfall_anomaly_pct < SEVERE_RAINFALL_DEFICIT_PCT
        and field_annual_rainfall_mm is not None
        and min_rainfall is not None
        and min_rainfall > field_annual_rainfall_mm * RAINFALL_DEFICIT_SAFETY_MARGIN
    ):
        return False, (
            f"Requires too much rainfall (min {min_rainfall:.0f}mm) under a severe "
            f"rainfall deficit ({rainfall_anomaly_pct:.0f}% below normal)"
        )

    # Region filter — only geographic (district/state) entries are enforced;
    # climate/irrigation category tags (dryland, irrigated, ...) are informational
    # only, since we cannot derive them from field.district/state alone.
    regions = pair.get("suitable_regions")
    if regions:
        geo_regions = [r for r in regions if r.lower() not in _REGION_CATEGORY_TAGS]
        if geo_regions:
            field_locations = {loc.lower() for loc in (district, state) if loc}
            if not field_locations or not any(r.lower() in field_locations for r in geo_regions):
                return False, f"Not suited to this field's region (requires: {', '.join(geo_regions)})"

    return True, None


def _build_explanation(
    pair: dict, score: float, stress_driver: Optional[str]
) -> List[str]:
    """
    Build a structured list of human-readable recommendation reasons.
    No DB or framework dependencies.
    """
    reasons: List[str] = []

    if (pair.get("nitrogen_benefit") or 0) >= 0.75:
        reasons.append(
            f"Good nitrogen-fixation synergy (score: {pair['nitrogen_benefit']:.0%})"
        )
    if (pair.get("root_complementarity") or 0) >= 0.75:
        reasons.append("Complementary root architecture reduces soil competition")
    if (pair.get("water_compatibility") or 0) >= 0.75:
        reasons.append("Water requirements are compatible")
    if (pair.get("drought_tolerance") or 0) >= 0.75 and stress_driver == "WATER_STRESS":
        reasons.append(
            "High drought tolerance — particularly beneficial under current water stress"
        )
    if (pair.get("pest_benefit") or 0) >= 0.65 and stress_driver == "POSSIBLE_PEST_DISEASE":
        reasons.append("Companion crop may help disrupt pest pressure")
    if (pair.get("canopy_compatibility") or 0) >= 0.75:
        reasons.append("Canopy architectures complement each other for light use")

    if not reasons:
        reasons.append(f"Overall compatibility score: {score}/100")

    return reasons


# ============================================================
# RecommendationEngine — DB-backed, used at runtime only
# ============================================================

class RecommendationEngine:
    """
    Full recommendation pipeline for one field.
    Requires a live async SQLAlchemy session.
    Isolated here so pure scoring functions remain testable without DB.
    """

    def __init__(self, db) -> None:  # AsyncSession
        self.db = db

    async def run(self, field_id, is_demo: Optional[bool] = None) -> list:
        """
        Run recommendation pipeline for one field and persist results.
        All DB imports are local to this method to allow engine.py to be
        imported in test contexts without SQLAlchemy being installed.

        is_demo controls the provenance flag on the persisted rows. Pass it
        explicitly from the caller (the real pipeline always passes False,
        the demo pipeline always passes True) rather than relying on
        field.is_demo — a field's demo flag can be stale relative to what
        this specific run actually computed (e.g. a demo-seeded field later
        analyzed with real credentials). Defaults to field.is_demo only for
        standalone callers that don't know better.
        """
        from uuid import UUID
        from sqlalchemy import select, desc

        # Late imports of app models (DB-dependent)
        from app.models.field import Field
        from app.models.prediction import (
            Recommendation,
            StressClass,
            StressDriver,
            StressPrediction,
        )

        field_result = await self.db.execute(
            select(Field).where(Field.id == field_id)
        )
        field = field_result.scalar_one_or_none()
        if not field or not field.crop:
            logger.warning("recommendation_skip_no_crop", field_id=str(field_id))
            return []

        row_is_demo = field.is_demo if is_demo is None else is_demo

        pred_result = await self.db.execute(
            select(StressPrediction)
            .where(StressPrediction.field_id == field_id)
            .order_by(desc(StressPrediction.prediction_date), desc(StressPrediction.created_at))
            .limit(1)
        )
        prediction = pred_result.scalar_one_or_none()

        stress_driver = prediction.stress_driver.value if prediction else None
        is_water_stressed = (
            prediction is not None
            and prediction.stress_class in (
                StressClass.MODERATE_STRESS, StressClass.SEVERE_STRESS
            )
            and prediction.stress_driver == StressDriver.WATER_STRESS
        )

        rainfall_anomaly_pct, field_annual_rainfall_mm = await self._get_rainfall_context(field_id)

        pairs = get_compatible_pairs(field.crop)
        if not pairs:
            logger.info(
                "no_knowledge_base_entries",
                field_id=str(field_id),
                crop=field.crop,
            )
            return []

        weights = _load_weights()
        scored_pairs = []
        not_recommended = []

        for pair in pairs:
            passes, rejection_reason = _filter_pair(
                pair=pair,
                season=field.season.value if field.season else None,
                soil_type=field.soil_type,
                is_water_stressed=is_water_stressed,
                rainfall_anomaly_pct=rainfall_anomaly_pct,
                field_annual_rainfall_mm=field_annual_rainfall_mm,
                district=field.district,
                state=field.state,
            )
            if not passes:
                not_recommended.append({"crop": pair["companion_crop"], "reason": rejection_reason})
                continue

            score = _score_pair(pair, weights, stress_driver)
            scored_pairs.append((score, pair))

        scored_pairs.sort(key=lambda x: x[0], reverse=True)
        top_pairs = scored_pairs[:3]

        recommendations = []
        for rank, (score, pair) in enumerate(top_pairs, start=1):
            reasons = _build_explanation(pair, score, stress_driver)

            rec = Recommendation(
                field_id=field_id,
                current_crop=field.crop,
                recommended_crop=pair["companion_crop"],
                rank=rank,
                compatibility_score=round(score, 1),
                confidence=pair.get("confidence"),
                reason="; ".join(reasons),
                reason_structured=reasons,
                expected_benefits=pair.get("agronomic_notes"),
                stress_alignment_note=(
                    f"Recommended considering current {stress_driver} conditions."
                    if stress_driver and stress_driver not in ("NONE", "UNKNOWN")
                    else None
                ),
                score_breakdown={
                    "root_complementarity": pair.get("root_complementarity"),
                    "nitrogen_benefit":     pair.get("nitrogen_benefit"),
                    "water_compatibility":  pair.get("water_compatibility"),
                    "canopy_compatibility": pair.get("canopy_compatibility"),
                    "pest_benefit":         pair.get("pest_benefit"),
                    "soil_compatibility":   pair.get("soil_compatibility"),
                    "drought_tolerance":    pair.get("drought_tolerance"),
                    "overall_score":        score,
                },
                knowledge_base_version=KNOWLEDGE_BASE_VERSION,
                model_version="RULE_BASED_v1.0",
                stress_prediction_id=prediction.id if prediction else None,
                is_demo=row_is_demo,
            )
            self.db.add(rec)
            recommendations.append(rec)

        await self.db.flush()
        logger.info(
            "recommendations_generated",
            field_id=str(field_id),
            crop=field.crop,
            count=len(recommendations),
        )
        return recommendations

    async def _get_rainfall_context(self, field_id) -> tuple[Optional[float], Optional[float]]:
        """
        Returns (latest_rainfall_anomaly_pct, observed_annual_rainfall_mm).

        `observed_annual_rainfall_mm` is the sum of rainfall_mm across this
        field's stored satellite observations from the last 365 days — an
        approximation from real recorded weather data, not a multi-year
        climatological normal. Either value is None when insufficient data
        is available, in which case the rainfall-deficit filter is a no-op.
        """
        from datetime import date, timedelta
        from app.repositories.satellite_repo import SatelliteRepository

        sat_repo = SatelliteRepository(self.db)
        window_start = date.today() - timedelta(days=365)
        observations = await sat_repo.get_by_field_and_daterange(field_id, window_start, date.today())

        if not observations:
            return None, None

        rainfall_values = [o.rainfall_mm for o in observations if o.rainfall_mm is not None]
        annual_rainfall = round(sum(rainfall_values), 1) if rainfall_values else None

        latest_anomaly = None
        for obs in reversed(observations):
            if obs.rainfall_anomaly_pct is not None:
                latest_anomaly = obs.rainfall_anomaly_pct
                break

        return latest_anomaly, annual_rainfall
