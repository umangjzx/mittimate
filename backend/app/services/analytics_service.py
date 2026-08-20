"""
Analytics service — district-level aggregations.

District summary uses the latest prediction per field (via PredictionRepository)
so the stress counts reflect each field's current state, not historical totals.

District trends builds weekly buckets from all predictions within the window,
grouping by ISO week. When less than `weeks` weeks of data exist, the available
range is returned with a note — the caller should surface this to the user.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.field import Field
from app.models.prediction import StressPrediction, StressClass, StressDriver


class AnalyticsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_district_summary(
        self,
        district: str,
        state: Optional[str] = None,
        season: Optional[str] = None,
    ) -> dict:
        # ---- Total fields ----
        q = select(func.count(Field.id)).where(Field.district == district)
        if state:
            q = q.where(Field.state == state)
        total_fields = (await self.db.execute(q)).scalar_one() or 0

        if total_fields == 0:
            return {
                "district": district,
                "state": state,
                "total_fields": 0,
                "stress_distribution": {
                    "healthy": 0, "mild_stress": 0,
                    "moderate_stress": 0, "severe_stress": 0,
                },
                "at_risk_pct": 0.0,
                "avg_health_score": None,
                "crop_distribution": {},
            }

        # ---- Latest prediction per field ----
        from app.repositories.prediction_repo import PredictionRepository
        pred_repo = PredictionRepository(self.db)

        # Get field IDs for this district
        fid_result = await self.db.execute(
            select(Field.id).where(Field.district == district)
        )
        field_ids = [row[0] for row in fid_result.all()]

        latest_map = await pred_repo.get_latest_per_field(field_ids=field_ids)

        counts = {
            "HEALTHY": 0, "MILD_STRESS": 0,
            "MODERATE_STRESS": 0, "SEVERE_STRESS": 0,
        }
        health_scores: list = []
        for pred in latest_map.values():
            cls = pred.stress_class.value if pred.stress_class else "MILD_STRESS"
            counts[cls] = counts.get(cls, 0) + 1
            if pred.health_score is not None:
                health_scores.append(pred.health_score)

        avg_score = (
            round(sum(health_scores) / len(health_scores), 1)
            if health_scores else None
        )

        # ---- Crop distribution ----
        crop_result = await self.db.execute(
            select(Field.crop, func.count(Field.id).label("n"))
            .where(Field.district == district, Field.crop.is_not(None))
            .group_by(Field.crop)
            .order_by(func.count(Field.id).desc())
        )
        crop_dist = {row[0]: row[1] for row in crop_result.all()}

        at_risk = counts["MODERATE_STRESS"] + counts["SEVERE_STRESS"]
        return {
            "district": district,
            "state": state,
            "total_fields": total_fields,
            "stress_distribution": {
                "healthy":          counts["HEALTHY"],
                "mild_stress":      counts["MILD_STRESS"],
                "moderate_stress":  counts["MODERATE_STRESS"],
                "severe_stress":    counts["SEVERE_STRESS"],
            },
            "at_risk_pct": round(at_risk / total_fields * 100, 1) if total_fields else 0,
            "avg_health_score": avg_score,
            "crop_distribution": crop_dist,
        }

    async def get_district_heatmap(self, district: str) -> dict:
        """GeoJSON point features for the district stress heatmap."""
        from app.repositories.prediction_repo import PredictionRepository

        result = await self.db.execute(
            select(Field).where(Field.district == district).limit(1000)
        )
        fields = result.scalars().all()
        if not fields:
            return {"type": "FeatureCollection", "features": []}

        field_ids = [f.id for f in fields]
        pred_repo = PredictionRepository(self.db)
        latest_map = await pred_repo.get_latest_per_field(field_ids=field_ids)

        features = []
        for f in fields:
            if not f.centroid_lat or not f.centroid_lon:
                continue
            pred = latest_map.get(f.id)
            features.append({
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [f.centroid_lon, f.centroid_lat],
                },
                "properties": {
                    "field_id": str(f.id),
                    "field_name": f.field_name,
                    "crop": f.crop,
                    "stress_class": pred.stress_class.value if pred else "NO_DATA",
                    "health_score": pred.health_score if pred else None,
                },
            })

        return {"type": "FeatureCollection", "features": features}

    async def get_district_trends(self, district: str, weeks: int = 8) -> dict:
        """
        Weekly stress distribution for the last `weeks` weeks.
        Buckets predictions by ISO week number.
        Returns data suitable for a stacked area chart.
        """
        cutoff = date.today() - timedelta(weeks=weeks)

        # Get field IDs for district
        fid_result = await self.db.execute(
            select(Field.id).where(Field.district == district)
        )
        field_ids = [row[0] for row in fid_result.all()]
        if not field_ids:
            return {
                "district": district,
                "weeks": weeks,
                "data": [],
                "note": f"No fields found in district '{district}'.",
            }

        # Fetch all predictions in the window
        pred_result = await self.db.execute(
            select(StressPrediction)
            .where(
                StressPrediction.field_id.in_(field_ids),
                StressPrediction.prediction_date >= cutoff,
            )
            .order_by(StressPrediction.prediction_date)
        )
        predictions = pred_result.scalars().all()

        if not predictions:
            return {
                "district": district,
                "weeks": weeks,
                "data": [],
                "note": (
                    "No prediction data in this window. "
                    "Run field analysis to generate trend data."
                ),
            }

        # Bucket by ISO week (year-W##)
        weekly: dict = {}
        for pred in predictions:
            iso = pred.prediction_date.isocalendar()
            week_label = f"W{iso.week:02d}"
            if week_label not in weekly:
                weekly[week_label] = {
                    "week": week_label,
                    "healthy": 0, "mild_stress": 0,
                    "moderate_stress": 0, "severe_stress": 0,
                }
            cls = pred.stress_class.value.lower() if pred.stress_class else "mild_stress"
            if cls in weekly[week_label]:
                weekly[week_label][cls] += 1

        data = list(weekly.values())

        # Warn if fewer weeks have data than requested
        note = None
        if len(data) < weeks:
            note = (
                f"Data available for {len(data)} of {weeks} requested weeks. "
                "More data builds up as the pipeline runs regularly."
            )

        return {"district": district, "weeks": weeks, "data": data, "note": note}

    async def get_system_quality_report(self) -> dict:
        from sqlalchemy import func as _func
        from app.models.satellite import SatelliteObservation

        total_fields = (
            await self.db.execute(select(_func.count(Field.id)))
        ).scalar_one() or 0
        total_obs = (
            await self.db.execute(
                select(_func.count(SatelliteObservation.id))
            )
        ).scalar_one() or 0

        return {
            "overall_quality_pct": 100.0 if total_obs > 0 else 0.0,
            "total_fields": total_fields,
            "total_observations": total_obs,
            "checks": [
                {
                    "check": "satellite_observations_present",
                    "passed": total_obs > 0,
                    "message": f"{total_obs} observations stored.",
                },
                {
                    "check": "fields_registered",
                    "passed": total_fields > 0,
                    "message": f"{total_fields} fields registered.",
                },
            ],
        }
