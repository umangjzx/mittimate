"""
Health service — builds health overviews and time series from stored predictions.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.prediction import StressClass, StressDriver
from app.models.satellite import SatelliteObservation
from app.models.prediction import StressPrediction
from app.schemas.health import (
    EvidencePoint,
    FieldHealthOverview,
    StressExplanation,
    TimeSeriesPoint,
    TimeSeriesResponse,
    HealthScoreRead,
)


HEALTH_CATEGORIES = [
    (settings.HEALTH_SCORE_EXCELLENT_MIN, "EXCELLENT"),
    (settings.HEALTH_SCORE_GOOD_MIN, "GOOD"),
    (settings.HEALTH_SCORE_WATCH_MIN, "WATCH"),
    (settings.HEALTH_SCORE_AT_RISK_MIN, "AT_RISK"),
    (0, "CRITICAL"),
]


def score_to_category(score: float) -> str:
    for threshold, label in HEALTH_CATEGORIES:
        if score >= threshold:
            return label
    return "CRITICAL"


class HealthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_field_health_overview(self, field_id: UUID) -> FieldHealthOverview:
        from app.repositories.field_repo import FieldRepository
        field_repo = FieldRepository(self.db)
        field = await field_repo.get_by_id(field_id)
        if not field:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Field not found.")

        # Latest stress prediction. Tie-break on created_at: two predictions
        # can legitimately share a prediction_date (e.g. a composite midpoint
        # date recurring across runs) — without this, "latest" is ambiguous
        # and can resolve to a stale row.
        pred_result = await self.db.execute(
            select(StressPrediction)
            .where(StressPrediction.field_id == field_id)
            .order_by(desc(StressPrediction.prediction_date), desc(StressPrediction.created_at))
            .limit(1)
        )
        pred = pred_result.scalar_one_or_none()

        # Latest satellite observation
        obs_result = await self.db.execute(
            select(SatelliteObservation)
            .where(SatelliteObservation.field_id == field_id)
            .order_by(desc(SatelliteObservation.observation_date))
            .limit(1)
        )
        obs = obs_result.scalar_one_or_none()

        overview = FieldHealthOverview(
            field_id=field.id,
            field_name=field.field_name,
            crop=field.crop,
            area_ha=field.area_ha,
            district=field.district,
            sowing_date=field.sowing_date,
            soil_type=field.soil_type,
        )

        if obs:
            overview.latest_observation_date = obs.observation_date
            overview.latest_ndvi = obs.ndvi
            overview.latest_rainfall_mm = obs.rainfall_mm
            overview.latest_temperature_c = obs.temperature_c
            overview.rainfall_anomaly_pct = obs.rainfall_anomaly_pct
            overview.latest_source = obs.source
            overview.latest_cloud_percentage = obs.cloud_percentage
            overview.gee_image_id = obs.gee_image_id

        if pred:
            overview.health_score = pred.health_score
            overview.health_category = score_to_category(pred.health_score) if pred.health_score else None
            overview.stress_class = pred.stress_class
            overview.stress_driver = pred.stress_driver
            overview.confidence = pred.confidence
            overview.is_demo = pred.is_demo
            if pred.explanation_structured:
                overview.explanation = StressExplanation(**pred.explanation_structured)

        if obs and obs.data_quality_score is not None:
            overview.data_quality_pct = round(obs.data_quality_score * 100, 1)

        return overview

    async def get_stress_history(self, field_id: UUID):
        """All StressPrediction rows for a field, most recent first."""
        from app.repositories.prediction_repo import PredictionRepository
        from app.schemas.health import StressPredictionRead

        pred_repo = PredictionRepository(self.db)
        history = await pred_repo.get_history_for_field(field_id)
        return [StressPredictionRead.model_validate(p) for p in history]

    async def get_timeseries(self, field_id: UUID, days: int = 90) -> TimeSeriesResponse:
        cutoff = date.today() - timedelta(days=days)

        result = await self.db.execute(
            select(SatelliteObservation)
            .where(
                SatelliteObservation.field_id == field_id,
                SatelliteObservation.observation_date >= cutoff,
            )
            .order_by(SatelliteObservation.observation_date)
        )
        observations = result.scalars().all()

        points = [
            TimeSeriesPoint(
                date=obs.observation_date,
                ndvi=obs.ndvi,
                gndvi=obs.gndvi,
                evi=obs.evi,
                savi=obs.savi,
                ndre=obs.ndre,
                ndwi=obs.ndwi,
                ndmi=obs.ndmi,
                vv=obs.vv,
                vh=obs.vh,
                vh_vv_ratio=obs.vh_vv_ratio,
                rainfall_mm=obs.rainfall_mm,
                temperature_c=obs.temperature_c,
                cloud_percentage=obs.cloud_percentage,
                source=obs.source,
                is_demo=obs.is_demo,
            )
            for obs in observations
        ]

        count = len(points)
        return TimeSeriesResponse(
            field_id=field_id,
            observations=points,
            count=count,
            date_range_start=points[0].date if points else None,
            date_range_end=points[-1].date if points else None,
            data_quality_note=None if count >= settings.MIN_OBSERVATIONS_FOR_BASELINE
            else f"Only {count} observations available. Minimum {settings.MIN_OBSERVATIONS_FOR_BASELINE} required for reliable analysis.",
        )
