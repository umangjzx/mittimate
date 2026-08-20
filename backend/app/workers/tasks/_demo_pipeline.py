"""
Demo pipeline — deterministic synthetic analysis.

Produces clearly labeled demo data when real GEE credentials are unavailable.
ALL rows written here carry is_demo=True and source="DEMO".
Demo data is NEVER mixed with production data and NEVER presented as
real satellite observations.

The demo pipeline mirrors the real pipeline structure so the full
application workflow (stress detection, recommendations, dashboard) is
fully exercisable without a GEE subscription.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from typing import List
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.satellite import SatelliteObservation

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Deterministic seed — same field always produces the same demo data
# ---------------------------------------------------------------------------

def _seed(field_id: UUID) -> int:
    return int(str(field_id).replace("-", "")[:8], 16) % 100_000


def _generate_demo_series(
    field_id: UUID,
    start: date,
    end: date,
    n: int = 8,
) -> List[dict]:
    """
    Generate a deterministic, physically plausible NDVI time series.
    Introduces a mild declining trend so stress detection has something to find.
    """
    rng = random.Random(_seed(field_id))
    base_ndvi = rng.uniform(0.48, 0.74)
    trend     = rng.choice([-0.010, -0.005, 0.003, -0.007])
    step_days = max(1, (end - start).days // n)

    series = []
    for i in range(n):
        obs_date = start + timedelta(days=i * step_days)
        if obs_date > end:
            break

        ndvi_val = max(0.08, min(0.90, base_ndvi + trend * i + rng.gauss(0, 0.018)))
        gndvi    = round(ndvi_val * rng.uniform(0.84, 0.94), 4)
        evi      = round(ndvi_val * rng.uniform(0.70, 0.85), 4)
        savi     = round(ndvi_val * rng.uniform(0.88, 0.98), 4)
        ndre     = round(ndvi_val * rng.uniform(0.58, 0.74), 4)
        ndwi     = round(rng.uniform(-0.15, 0.30), 4)
        ndmi     = round(rng.uniform(-0.25, 0.22), 4)
        vv       = round(rng.uniform(-15.0, -8.0), 2)
        vh       = round(rng.uniform(-22.0, -14.0), 2)

        series.append({
            "date":             obs_date,
            "ndvi":             round(ndvi_val, 4),
            "gndvi":            gndvi,
            "evi":              evi,
            "savi":             savi,
            "ndre":             ndre,
            "ndwi":             ndwi,
            "ndmi":             ndmi,
            "vv":               vv,
            "vh":               vh,
            "vh_vv_ratio":      round(vh - vv, 2),
            "cloud_percentage": round(rng.uniform(0, 18), 1),
            "rainfall_mm":      round(rng.uniform(0, 55), 1),
            "temperature_c":    round(rng.uniform(22, 36), 1),
            "data_quality_score": round(rng.uniform(0.72, 0.98), 3),
        })
    return series


async def run_demo_pipeline(
    db: AsyncSession,
    field_id: UUID,
    start: date,
    end: date,
) -> dict:
    """
    DEMO MODE:
      1. Generate deterministic synthetic observations
      2. Persist with is_demo=True, source="DEMO"
      3. Build a synthetic historical baseline
      4. Run rule-based stress detection
      5. Run recommendation engine
    Returns a result summary dict.
    """
    from sqlalchemy import select
    from app.models.field import Field
    from app.services.baseline_service import BaselineService
    from app.services.stress_service import StressService
    from recommendation.rules.engine import RecommendationEngine

    logger.info("demo_pipeline_start field_id=%s", field_id)

    # Load field
    field_result = await db.execute(select(Field).where(Field.id == field_id))
    field = field_result.scalar_one_or_none()
    if not field:
        raise RuntimeError(f"Field {field_id} not found")

    # ------------------------------------------------------------------
    # 1. Generate and persist demo observations
    # ------------------------------------------------------------------
    series = _generate_demo_series(field_id, start, end)
    obs_objects: List[SatelliteObservation] = []

    for s in series:
        # Check for existing (idempotent)
        existing = await db.execute(
            select(SatelliteObservation).where(
                SatelliteObservation.field_id == field_id,
                SatelliteObservation.source == "DEMO",
                SatelliteObservation.observation_date == s["date"],
            )
        )
        obs = existing.scalar_one_or_none()

        if obs is None:
            obs = SatelliteObservation(
                field_id=field_id,
                source="DEMO",
                observation_date=s["date"],
                cloud_percentage=s["cloud_percentage"],
                ndvi=s["ndvi"], gndvi=s["gndvi"], evi=s["evi"],
                savi=s["savi"], ndre=s["ndre"], ndwi=s["ndwi"], ndmi=s["ndmi"],
                vv=s["vv"], vh=s["vh"], vh_vv_ratio=s["vh_vv_ratio"],
                rainfall_mm=s["rainfall_mm"], temperature_c=s["temperature_c"],
                data_quality_score=s["data_quality_score"],
                is_demo=True,
            )
            db.add(obs)
        else:
            # Update values (re-run is safe)
            for key in ("ndvi", "gndvi", "evi", "savi", "ndre", "ndwi", "ndmi",
                        "vv", "vh", "vh_vv_ratio", "rainfall_mm", "temperature_c",
                        "data_quality_score", "cloud_percentage"):
                setattr(obs, key, s[key])

        obs_objects.append(obs)

    await db.flush()

    # ------------------------------------------------------------------
    # 2. Build synthetic baseline from the generated series
    # ------------------------------------------------------------------
    baseline_svc = BaselineService(db)
    baselines = await baseline_svc.compute_baseline_for_field(field_id)

    # ------------------------------------------------------------------
    # 3. Run stress detection (Layer A rule-based only, via StressService)
    # ------------------------------------------------------------------
    stress_svc = StressService(db)
    prediction = await stress_svc.predict_and_persist(field_id, is_demo=True)
    health_score = prediction.get("health_score") if prediction else None

    # ------------------------------------------------------------------
    # 4. Run recommendation engine
    # ------------------------------------------------------------------
    if field.crop:
        rec_engine = RecommendationEngine(db)
        await rec_engine.run(field_id, is_demo=True)

    await db.flush()

    logger.info(
        "demo_pipeline_complete",
        field_id=str(field_id),
        obs_count=len(series),
        stress_class=prediction["stress_class"] if prediction else None,
        health_score=health_score,
    )

    return {
        "field_id":              str(field_id),
        "observations_created":  len(series),
        "baselines_computed":    len(baselines),
        "stress_class":          prediction["stress_class"] if prediction else None,
        "health_score":          health_score,
        "demo_mode":             True,
        "note":                  (
            "All data is synthetic and labeled is_demo=True. "
            "Configure GEE credentials and set DEMO_MODE=false for real analysis."
        ),
    }
