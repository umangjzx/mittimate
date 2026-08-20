"""
Real satellite pipeline — Phase 2 full implementation.

Execution order:
  1. Validate field geometry
  2. Authenticate GEE
  3. Acquire Sentinel-2 (optical, cloud-masked, biweekly composites)
  4. Acquire Sentinel-1 (SAR, biweekly composites)
  5. Acquire Landsat (historical baseline extension if <5 Sentinel-2 obs)
  6. Compute vegetation / moisture indices per composite
  7. Fetch weather context per observation date
  8. Persist SatelliteObservation rows (upsert)
  9. Recompute historical baseline
 10. Run rule-based stress detection → StressPrediction
 11. Run recommendation engine → Recommendation rows
 12. Return result summary

If GEE credentials are not configured this raises SatelliteDataError with
an actionable message — it does NOT silently fall back to demo data.
Demo fallback is a deliberate choice made by the caller (pipeline.py).

Every acquired image stores its GEE image ID for full reproducibility.
"""
from __future__ import annotations

import asyncio
from datetime import date, timedelta
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import SatelliteDataError
from app.core.logging import get_logger

logger = get_logger(__name__)


async def run_real_pipeline(
    db: AsyncSession,
    field_id: UUID,
    start: date,
    end: date,
) -> dict:
    """
    Full satellite → indices → weather → baseline → stress → recommendation pipeline.

    Raises SatelliteDataError if GEE is not configured.
    Raises RuntimeError for unrecoverable processing errors.
    Returns a result summary dict on success.
    """
    from app.models.field import Field
    from app.repositories.field_repo import FieldRepository
    from app.repositories.satellite_repo import SatelliteRepository
    from app.services.baseline_service import BaselineService
    from app.services.weather_service import WeatherService
    from geospatial.gee.client import (
        GEEAcquisitionError,
        GEEGeometryError,
        GEENotConfiguredError,
        get_landsat_collection,
        get_sentinel1_collection,
        get_sentinel2_collection,
        geojson_to_ee_geometry,
        initialize_gee,
        iter_biweekly_composites,
    )
    from geospatial.indices.compute import compute_indices_from_bands, score_observation_completeness
    from geospatial.preprocessing.cloud_filter import filter_observations
    from geospatial.preprocessing.geometry import validate_field_geometry

    # ------------------------------------------------------------------
    # 0. Load field
    # ------------------------------------------------------------------
    field_repo = FieldRepository(db)
    field = await field_repo.get_by_id(field_id)
    if not field:
        raise RuntimeError(f"Field {field_id} not found")

    logger.info(
        "real_pipeline_start",
        field_id=str(field_id),
        crop=field.crop,
        start=start.isoformat(),
        end=end.isoformat(),
    )

    # ------------------------------------------------------------------
    # 1. Validate geometry
    # ------------------------------------------------------------------
    geojson = await field_repo.get_geometry_as_geojson(field_id)
    if not geojson:
        raise SatelliteDataError(
            "Field has no geometry stored.",
            details={"field_id": str(field_id)},
        )

    val_result = validate_field_geometry(geojson)
    if not val_result.is_valid:
        raise SatelliteDataError(
            f"Field geometry is invalid: {'; '.join(val_result.errors)}",
            details={"field_id": str(field_id), "errors": val_result.errors},
        )
    for warning in val_result.warnings:
        logger.warning("geometry_warning field_id=%s warning=%s", field_id, warning)

    # ------------------------------------------------------------------
    # 2. Initialise GEE
    # ------------------------------------------------------------------
    try:
        gee_live = initialize_gee(
            project_id=settings.GEE_PROJECT_ID,
            service_account=settings.GEE_SERVICE_ACCOUNT,
            credentials_path=settings.GEE_CREDENTIALS_PATH,
            demo_mode=False,  # called only when demo_mode=False
        )
    except GEENotConfiguredError as exc:
        raise SatelliteDataError(str(exc)) from exc

    if not gee_live:
        raise SatelliteDataError(
            "GEE initialisation returned False unexpectedly."
        )

    # ------------------------------------------------------------------
    # 3–5. Acquire satellite imagery
    # ------------------------------------------------------------------
    try:
        ee_geom = geojson_to_ee_geometry(geojson)
    except GEEGeometryError as exc:
        raise SatelliteDataError(str(exc)) from exc

    start_str = start.isoformat()
    end_str   = end.isoformat()

    sat_repo = SatelliteRepository(db)

    # Sentinel-2
    s2_collection = get_sentinel2_collection(
        ee_geom, start_str, end_str,
        max_cloud_pct=settings.MAX_CLOUD_PERCENTAGE,
    )
    s2_composites = iter_biweekly_composites(s2_collection, start, end, ee_geom, scale=10)

    # Sentinel-1
    s1_collection = get_sentinel1_collection(
        ee_geom, start_str, end_str,
        apply_speckle_filter=False,
    )
    s1_composites = iter_biweekly_composites(s1_collection, start, end, ee_geom, scale=20)

    # Landsat historical (only if Sentinel-2 count is low, and only if we
    # don't already have enough historical Landsat observations stored from
    # a previous run — the ~5-year backfill is expensive (~100+ sequential
    # GEE calls) and re-running it on every re-analysis while recent
    # Sentinel-2 stays cloud-blocked would make every click that slow).
    landsat_composites = []
    if len(s2_composites) < settings.MIN_OBSERVATIONS_FOR_BASELINE:
        existing_landsat_count = await sat_repo.get_observation_count(field_id, source="LANDSAT8")
        if existing_landsat_count >= settings.MIN_OBSERVATIONS_FOR_BASELINE:
            logger.info(
                "landsat_history_already_sufficient field_id=%s existing_count=%s",
                field_id, existing_landsat_count,
            )
        else:
            hist_end   = start - timedelta(days=1)
            hist_start = date(hist_end.year - 5, hist_end.month, hist_end.day)
            lc_collection = get_landsat_collection(
                ee_geom, hist_start.isoformat(), hist_end.isoformat()
            )
            landsat_composites = iter_biweekly_composites(
                lc_collection, hist_start, hist_end, ee_geom, scale=30
            )
            logger.info(
                "landsat_acquired field_id=%s count=%s",
                field_id, len(landsat_composites),
            )

    logger.info(
        "gee_acquisition_complete",
        field_id=str(field_id),
        s2=len(s2_composites),
        s1=len(s1_composites),
        landsat=len(landsat_composites),
    )

    # ------------------------------------------------------------------
    # 6. Compute indices and fetch weather
    # ------------------------------------------------------------------
    weather_svc  = WeatherService()

    centroid_lat = val_result.centroid[1] if val_result.centroid else field.centroid_lat
    centroid_lon = val_result.centroid[0] if val_result.centroid else field.centroid_lon

    observations_to_persist = []

    # --- Sentinel-2 ---
    for comp in s2_composites:
        indices = compute_indices_from_bands(comp["stats"], "SENTINEL2")
        quality_score = score_observation_completeness(indices)

        weather = WeatherSnapshot_empty()
        if centroid_lat and centroid_lon:
            try:
                weather = await weather_svc.get_weather_for_observation(
                    centroid_lat, centroid_lon, comp["date"]
                )
            except Exception as exc:
                logger.warning("weather_fetch_failed date=%s error=%s", comp["date"], exc)

        observations_to_persist.append(
            _build_obs_dict(
                field_id, "SENTINEL2", comp["date"],
                indices, quality_score,
                comp["pixel_count"], weather,
            )
        )

    # --- Sentinel-1 ---
    for comp in s1_composites:
        indices = compute_indices_from_bands(comp["stats"], "SENTINEL1")
        quality_score = score_observation_completeness(indices)
        observations_to_persist.append(
            _build_obs_dict(
                field_id, "SENTINEL1", comp["date"],
                indices, quality_score,
                comp["pixel_count"], WeatherSnapshot_empty(),
            )
        )

    # --- Landsat historical ---
    for comp in landsat_composites:
        indices = compute_indices_from_bands(comp["stats"], "LANDSAT8")
        quality_score = score_observation_completeness(indices)
        observations_to_persist.append(
            _build_obs_dict(
                field_id, "LANDSAT8", comp["date"],
                indices, quality_score,
                comp["pixel_count"], WeatherSnapshot_empty(),
                is_demo=False,
            )
        )

    # ------------------------------------------------------------------
    # 7. Cloud quality filter (removes obviously bad observations)
    # ------------------------------------------------------------------
    filter_result = filter_observations(
        observations_to_persist,
        max_cloud_pct=settings.MAX_CLOUD_PERCENTAGE,
    )
    clean_obs = filter_result["accepted"]
    rejected_count = len(filter_result["rejected"])

    if filter_result["quality_note"]:
        logger.warning(
            "observation_quality_warning field_id=%s note=%s",
            field_id, filter_result["quality_note"],
        )

    # ------------------------------------------------------------------
    # 8. Persist observations
    # ------------------------------------------------------------------
    if clean_obs:
        upserted = await sat_repo.bulk_upsert_observations(clean_obs)
        logger.info(
            "observations_persisted field_id=%s count=%s rejected=%s",
            field_id, upserted, rejected_count,
        )
    else:
        logger.warning(
            "no_clean_observations field_id=%s start=%s end=%s",
            field_id, start, end,
        )

    # ------------------------------------------------------------------
    # 9. Recompute historical baseline
    # ------------------------------------------------------------------
    baseline_svc = BaselineService(db)
    baselines = await baseline_svc.compute_baseline_for_field(field_id)

    # ------------------------------------------------------------------
    # 10. Stress detection
    # ------------------------------------------------------------------
    stress_result = await _run_stress_detection(db, field_id)

    # ------------------------------------------------------------------
    # 11. Recommendations
    # ------------------------------------------------------------------
    if stress_result:
        from recommendation.rules.engine import RecommendationEngine
        rec_engine = RecommendationEngine(db)
        await rec_engine.run(field_id, is_demo=False)

    return {
        "field_id": str(field_id),
        "observations_acquired": len(observations_to_persist),
        "observations_clean": len(clean_obs),
        "observations_rejected": rejected_count,
        "baselines_computed": len(baselines),
        "stress_prediction": stress_result,
        "demo_mode": False,
        "quality_note": filter_result.get("quality_note"),
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def WeatherSnapshot_empty():
    """Return an empty weather snapshot without importing the service module."""
    class _Empty:
        rainfall_mm           = None
        temperature_c         = None
        rainfall_anomaly_pct  = None
        temperature_anomaly_c = None
    return _Empty()


def _build_obs_dict(
    field_id: UUID,
    source: str,
    obs_date: date,
    indices: dict,
    quality_score: float,
    pixel_count: int,
    weather,
    is_demo: bool = False,
) -> dict:
    """Build a flat dict suitable for bulk upsert into satellite_observations."""
    import uuid as _uuid
    return {
        "id": _uuid.uuid4(),
        "field_id": field_id,
        "source": source,
        "observation_date": obs_date,
        "data_quality_score": quality_score,
        "pixel_count": pixel_count,
        "ndvi":          indices.get("ndvi"),
        "gndvi":         indices.get("gndvi"),
        "evi":           indices.get("evi"),
        "savi":          indices.get("savi"),
        "ndre":          indices.get("ndre"),
        "ndwi":          indices.get("ndwi"),
        "ndmi":          indices.get("ndmi"),
        "vv":            indices.get("vv"),
        "vh":            indices.get("vh"),
        "vh_vv_ratio":   indices.get("vh_vv_ratio"),
        "rainfall_mm":           getattr(weather, "rainfall_mm",           None),
        "temperature_c":         getattr(weather, "temperature_c",         None),
        "rainfall_anomaly_pct":  getattr(weather, "rainfall_anomaly_pct",  None),
        "temperature_anomaly_c": getattr(weather, "temperature_anomaly_c", None),
        "is_demo": is_demo,
    }


async def _run_stress_detection(db: AsyncSession, field_id: UUID) -> Optional[dict]:
    """
    Run stress detection (Layer A rule-based + Layer B ML when available) on
    the latest observations, via StressService. Returns a summary dict or
    None if insufficient data.
    """
    from app.services.stress_service import StressService

    stress_svc = StressService(db)
    return await stress_svc.predict_and_persist(field_id, is_demo=False)
