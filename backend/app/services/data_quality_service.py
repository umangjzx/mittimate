"""
Data quality monitoring service.

Every category below is backed by real stored data — observation counts,
cloud cover, quality scores, baseline coverage, prediction freshness — not
placeholder checks. get_category_detail() powers the drill-down: clicking a
category in the UI shows the actual underlying records and why each one is
considered valid, cloudy, low-quality, stale, or missing.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

STALE_THRESHOLD_DAYS = 10
MIN_OBSERVATIONS_FOR_BASELINE = 5
MAX_CLOUD_PERCENTAGE = 30.0


class DataQualityService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_system_quality_report(self) -> dict:
        from sqlalchemy import func, select
        from app.models.field import Field
        from app.models.satellite import SatelliteObservation, HistoricalBaseline
        from app.models.prediction import StressPrediction

        total_fields = (await self.db.execute(select(func.count(Field.id)))).scalar_one()
        total_obs = (await self.db.execute(select(func.count(SatelliteObservation.id)))).scalar_one()
        fields_with_crop = (
            await self.db.execute(select(func.count(Field.id)).where(Field.crop.isnot(None)))
        ).scalar_one()

        # ---- Satellite observations: cloud/quality breakdown ----
        # NDVI is an optical index — SENTINEL1 is SAR (radar) and legitimately
        # has no NDVI regardless of cloud cover, so the "missing index" check
        # only applies to optical sources. Radar's whole advantage is that
        # cloud cover doesn't affect it.
        OPTICAL_SOURCES = ["SENTINEL2", "LANDSAT8", "LANDSAT9"]
        cloudy_obs = (
            await self.db.execute(
                select(func.count(SatelliteObservation.id)).where(
                    SatelliteObservation.source.in_(OPTICAL_SOURCES),
                    SatelliteObservation.cloud_percentage > MAX_CLOUD_PERCENTAGE,
                )
            )
        ).scalar_one()
        null_index_obs = (
            await self.db.execute(
                select(func.count(SatelliteObservation.id)).where(
                    SatelliteObservation.source.in_(OPTICAL_SOURCES),
                    SatelliteObservation.ndvi.is_(None),
                )
            )
        ).scalar_one()
        null_sar_obs = (
            await self.db.execute(
                select(func.count(SatelliteObservation.id)).where(
                    SatelliteObservation.source == "SENTINEL1",
                    SatelliteObservation.vv.is_(None),
                )
            )
        ).scalar_one()
        valid_obs = total_obs - cloudy_obs - null_index_obs - null_sar_obs
        valid_obs = max(valid_obs, 0)

        # ---- Baselines: which fields have enough observations ----
        obs_count_result = await self.db.execute(
            select(SatelliteObservation.field_id, func.count(SatelliteObservation.id))
            .group_by(SatelliteObservation.field_id)
        )
        obs_counts = dict(obs_count_result.all())
        fields_with_baseline_data = sum(
            1 for c in obs_counts.values() if c >= MIN_OBSERVATIONS_FOR_BASELINE
        )
        total_baselines = (
            await self.db.execute(select(func.count(HistoricalBaseline.id)))
        ).scalar_one()

        # ---- Prediction freshness ----
        from app.repositories.prediction_repo import PredictionRepository
        pred_repo = PredictionRepository(self.db)
        latest_map = await pred_repo.get_latest_per_field()
        cutoff = date.today() - timedelta(days=STALE_THRESHOLD_DAYS)
        fresh_predictions = sum(
            1 for p in latest_map.values() if p.prediction_date and p.prediction_date >= cutoff
        )
        stale_predictions = len(latest_map) - fresh_predictions
        fields_without_predictions = total_fields - len(latest_map)

        overall_quality_pct = (
            round(valid_obs / total_obs * 100, 1) if total_obs > 0 else 0.0
        )

        return {
            "overall_quality_pct": overall_quality_pct,
            "total_fields": total_fields,
            "total_observations": total_obs,
            "checks": [
                {
                    "check": "satellite_observations",
                    "label": "Satellite Observations",
                    "passed": valid_obs > 0 and cloudy_obs / total_obs < 0.5 if total_obs else False,
                    "message": (
                        f"{valid_obs} of {total_obs} observations pass quality checks "
                        f"({cloudy_obs} excessive cloud cover, {null_index_obs} missing optical "
                        f"index, {null_sar_obs} missing radar backscatter)."
                    ),
                    "drilldown": True,
                },
                {
                    "check": "baseline_coverage",
                    "label": "Historical Baselines",
                    "passed": fields_with_baseline_data == total_fields and total_fields > 0,
                    "message": (
                        f"{fields_with_baseline_data} of {total_fields} fields have "
                        f"at least {MIN_OBSERVATIONS_FOR_BASELINE} observations for a reliable "
                        f"baseline ({total_baselines} baselines computed)."
                    ),
                    "drilldown": True,
                },
                {
                    "check": "prediction_freshness",
                    "label": "Prediction Freshness",
                    "passed": stale_predictions == 0 and fields_without_predictions == 0,
                    "message": (
                        f"{fresh_predictions} fields analyzed within the last "
                        f"{STALE_THRESHOLD_DAYS} days, {stale_predictions} stale, "
                        f"{fields_without_predictions} never analyzed."
                    ),
                    "drilldown": True,
                },
                {
                    "check": "fields_with_crop_assigned",
                    "label": "Field Registration",
                    "passed": total_fields > 0 and fields_with_crop == total_fields,
                    "message": f"{fields_with_crop} of {total_fields} fields have a crop assigned.",
                    "drilldown": True,
                },
            ],
        }

    async def get_category_detail(self, category: str) -> dict:
        """Real underlying records for one data-quality category, for drill-down."""
        if category == "satellite_observations":
            return await self._detail_satellite_observations()
        if category == "baseline_coverage":
            return await self._detail_baselines()
        if category == "prediction_freshness":
            return await self._detail_prediction_freshness()
        if category == "fields_with_crop_assigned":
            return await self._detail_field_registration()
        return {"category": category, "rows": [], "note": "Unknown category."}

    async def _detail_satellite_observations(self) -> dict:
        from sqlalchemy import select, desc
        from app.models.field import Field
        from app.models.satellite import SatelliteObservation

        result = await self.db.execute(
            select(SatelliteObservation, Field.field_name)
            .join(Field, Field.id == SatelliteObservation.field_id)
            .order_by(desc(SatelliteObservation.observation_date))
            .limit(50)
        )
        OPTICAL_SOURCES = {"SENTINEL2", "LANDSAT8", "LANDSAT9"}
        rows = []
        for obs, field_name in result.all():
            is_radar = obs.source == "SENTINEL1"
            if is_radar:
                if obs.vv is None or obs.vh is None:
                    status, reason = "invalid", "No radar backscatter (VV/VH) computed for this pass."
                elif obs.data_quality_score is not None and obs.data_quality_score < 0.6:
                    status, reason = "incomplete", f"Data quality score {obs.data_quality_score:.2f} is below 0.60."
                else:
                    status, reason = "valid", "Radar (SAR) pass — not affected by cloud cover; VV/VH present."
            elif obs.source in OPTICAL_SOURCES and obs.ndvi is None:
                status, reason = "invalid", "No vegetation index computed for this pass (likely full cloud cover)."
            elif obs.cloud_percentage is not None and obs.cloud_percentage > MAX_CLOUD_PERCENTAGE:
                status, reason = "suspicious", f"Cloud cover {obs.cloud_percentage:.0f}% exceeds the {MAX_CLOUD_PERCENTAGE:.0f}% threshold - indices may be unreliable."
            elif obs.data_quality_score is not None and obs.data_quality_score < 0.6:
                status, reason = "incomplete", f"Data quality score {obs.data_quality_score:.2f} is below 0.60."
            else:
                status, reason = "valid", "Passed cloud-cover and index-completeness checks."

            rows.append({
                "field_name": field_name,
                "date": str(obs.observation_date),
                "source": obs.source,
                "ndvi": obs.ndvi,
                "cloud_percentage": obs.cloud_percentage,
                "data_quality_score": obs.data_quality_score,
                "valid_pixel_pct": obs.valid_pixel_pct,
                "gee_image_id": obs.gee_image_id,
                "is_demo": obs.is_demo,
                "status": status,
                "reason": reason,
            })
        return {"category": "satellite_observations", "rows": rows, "total_shown": len(rows)}

    async def _detail_baselines(self) -> dict:
        from sqlalchemy import select, func
        from app.models.field import Field
        from app.models.satellite import SatelliteObservation, HistoricalBaseline

        obs_count_result = await self.db.execute(
            select(SatelliteObservation.field_id, func.count(SatelliteObservation.id))
            .group_by(SatelliteObservation.field_id)
        )
        obs_counts = dict(obs_count_result.all())

        baseline_count_result = await self.db.execute(
            select(HistoricalBaseline.field_id, func.count(HistoricalBaseline.id))
            .group_by(HistoricalBaseline.field_id)
        )
        baseline_counts = dict(baseline_count_result.all())

        fields_result = await self.db.execute(select(Field.id, Field.field_name, Field.crop))
        rows = []
        for field_id, field_name, crop in fields_result.all():
            n_obs = obs_counts.get(field_id, 0)
            n_baselines = baseline_counts.get(field_id, 0)
            if n_obs >= MIN_OBSERVATIONS_FOR_BASELINE and n_baselines > 0:
                status, reason = "valid", f"{n_obs} observations, {n_baselines} baseline period(s) computed."
            elif n_obs >= MIN_OBSERVATIONS_FOR_BASELINE:
                status, reason = "incomplete", f"{n_obs} observations available but no baseline computed yet — run analysis."
            else:
                status, reason = "insufficient", f"Only {n_obs} of {MIN_OBSERVATIONS_FOR_BASELINE} required observations collected."
            rows.append({
                "field_name": field_name, "crop": crop,
                "observation_count": n_obs, "baseline_periods": n_baselines,
                "status": status, "reason": reason,
            })
        rows.sort(key=lambda r: r["observation_count"])
        return {"category": "baseline_coverage", "rows": rows, "total_shown": len(rows)}

    async def _detail_prediction_freshness(self) -> dict:
        from sqlalchemy import select
        from app.models.field import Field
        from app.repositories.prediction_repo import PredictionRepository

        pred_repo = PredictionRepository(self.db)
        latest_map = await pred_repo.get_latest_per_field()
        fields_result = await self.db.execute(select(Field.id, Field.field_name, Field.crop))

        rows = []
        today = date.today()
        for field_id, field_name, crop in fields_result.all():
            pred = latest_map.get(field_id)
            if pred is None:
                rows.append({
                    "field_name": field_name, "crop": crop,
                    "last_prediction_date": None, "days_ago": None,
                    "stress_class": None, "prediction_method": None,
                    "status": "missing", "reason": "No analysis has ever been run for this field.",
                })
                continue
            days_ago = (today - pred.prediction_date).days if pred.prediction_date else None
            if days_ago is None:
                status, reason = "missing", "Prediction has no date recorded."
            elif days_ago > STALE_THRESHOLD_DAYS:
                status, reason = "stale", f"Last analyzed {days_ago} days ago — exceeds the {STALE_THRESHOLD_DAYS}-day freshness threshold."
            else:
                status, reason = "valid", f"Analyzed {days_ago} day(s) ago."
            rows.append({
                "field_name": field_name, "crop": crop,
                "last_prediction_date": str(pred.prediction_date) if pred.prediction_date else None,
                "days_ago": days_ago,
                "stress_class": pred.stress_class.value if pred.stress_class else None,
                "prediction_method": pred.prediction_method.value if pred.prediction_method else None,
                "status": status, "reason": reason,
            })
        rows.sort(key=lambda r: (r["days_ago"] is None, r["days_ago"] or 0), reverse=True)
        return {"category": "prediction_freshness", "rows": rows, "total_shown": len(rows)}

    async def _detail_field_registration(self) -> dict:
        from sqlalchemy import select
        from app.models.field import Field

        fields_result = await self.db.execute(select(Field))
        rows = []
        for f in fields_result.scalars().all():
            missing = []
            if not f.crop:
                missing.append("crop")
            if not f.sowing_date:
                missing.append("sowing date")
            if not f.district:
                missing.append("district")
            if not f.soil_type:
                missing.append("soil type")
            status = "valid" if not missing else "incomplete"
            reason = "All key fields populated." if not missing else f"Missing: {', '.join(missing)}."
            rows.append({
                "field_name": f.field_name, "crop": f.crop, "district": f.district,
                "sowing_date": str(f.sowing_date) if f.sowing_date else None,
                "soil_type": f.soil_type, "area_ha": f.area_ha,
                "status": status, "reason": reason,
            })
        return {"category": "fields_with_crop_assigned", "rows": rows, "total_shown": len(rows)}
