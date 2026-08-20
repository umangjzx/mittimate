"""
System health and metadata endpoints.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.api.v1.deps import require_admin
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User

router = APIRouter(prefix="/system", tags=["System"])


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)) -> dict:
    """
    System health check. Returns status of all critical services.
    Used by load balancers and monitoring.
    """
    checks: dict = {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "demo_mode": settings.DEMO_MODE,
        "services": {},
    }

    # Database
    try:
        await db.execute(text("SELECT 1"))
        checks["services"]["database"] = "ok"
    except Exception as e:
        checks["services"]["database"] = f"error: {str(e)}"
        checks["status"] = "degraded"

    # Redis / Celery (check connection)
    try:
        import redis
        r = redis.from_url(settings.REDIS_URL)
        r.ping()
        checks["services"]["redis"] = "ok"
        r.close()
    except Exception as e:
        checks["services"]["redis"] = f"error: {str(e)}"
        checks["status"] = "degraded"

    # GEE
    if settings.GEE_USE_DEMO_MODE:
        checks["services"]["gee"] = "demo_mode"
    else:
        checks["services"]["gee"] = "configured"

    return checks


@router.get("/models")
async def list_models(db: AsyncSession = Depends(get_db)) -> dict:
    """List all registered model versions."""
    from app.repositories.model_repo import ModelRepository
    repo = ModelRepository(db)
    models = await repo.list_active()
    return {"models": [{"name": m.model_name, "version": m.version, "status": m.status} for m in models]}


@router.get("/data-quality")
async def data_quality(db: AsyncSession = Depends(get_db)) -> dict:
    """System-wide data quality report."""
    from app.services.data_quality_service import DataQualityService
    svc = DataQualityService(db)
    return await svc.get_system_quality_report()


@router.get("/data-quality/{category}")
async def data_quality_detail(category: str, db: AsyncSession = Depends(get_db)) -> dict:
    """Drill-down: the real underlying records behind one data-quality category."""
    from app.services.data_quality_service import DataQualityService
    svc = DataQualityService(db)
    return await svc.get_category_detail(category)


STALE_THRESHOLD_DAYS = 10


@router.get("/overview")
async def system_overview(db: AsyncSession = Depends(get_db)) -> dict:
    """
    Platform-wide KPI metrics for the home dashboard OverviewMetrics component.
    Requires auth in production — open here for dashboard convenience.
    """
    from sqlalchemy import func, select
    from app.models.field import Field
    from app.models.prediction import StressPrediction, StressClass, StressDriver
    from app.repositories.prediction_repo import PredictionRepository

    total_fields = (await db.execute(select(func.count(Field.id)))).scalar_one() or 0

    pred_repo = PredictionRepository(db)
    # Get latest prediction per field
    latest_map = await pred_repo.get_latest_per_field()

    counts = {"HEALTHY": 0, "MILD_STRESS": 0, "MODERATE_STRESS": 0,
              "SEVERE_STRESS": 0, "NO_DATA": 0}
    health_scores: list = []
    water_stress = 0
    nutrient_stress = 0

    for pred in latest_map.values():
        cls = pred.stress_class.value if pred.stress_class else "NO_DATA"
        counts[cls] = counts.get(cls, 0) + 1
        if pred.health_score is not None:
            health_scores.append(pred.health_score)
        if pred.stress_driver and pred.stress_driver.value == "WATER_STRESS":
            water_stress += 1
        if pred.stress_driver and pred.stress_driver.value == "NUTRIENT_STRESS":
            nutrient_stress += 1

    fields_with_predictions = len(latest_map)
    no_data = total_fields - fields_with_predictions + counts.get("NO_DATA", 0)
    avg_score = round(sum(health_scores) / len(health_scores), 1) if health_scores else None
    water_pct = round(water_stress / total_fields * 100, 1) if total_fields > 0 else None
    nutrient_pct = round(nutrient_stress / total_fields * 100, 1) if total_fields > 0 else None

    return {
        "total_fields": total_fields,
        "healthy": counts["HEALTHY"],
        "mild_stress": counts["MILD_STRESS"],
        "at_risk": counts["MODERATE_STRESS"] + counts["SEVERE_STRESS"],
        "critical": counts["SEVERE_STRESS"],
        "no_data": no_data,
        "avg_health_score": avg_score,
        "water_stress_pct": water_pct,
        "nutrient_stress_pct": nutrient_pct,
    }


@router.get("/pipeline-health")
async def pipeline_health(
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    GEE availability and per-field satellite data freshness summary.
    Used to spot fields the pipeline has stopped updating.
    Admin-only — internal operational detail, not a public health probe.
    """
    from datetime import date as _date

    from app.repositories.satellite_repo import SatelliteRepository
    from app.schemas.pipeline import PipelineHealthResponse

    try:
        from geospatial.gee.client import initialize_gee
        # A live check, not a flag read: is_gee_available() only reports
        # whether *this process* has already called initialize_gee() and
        # had it succeed. The Celery worker does that as part of every real
        # pipeline run, but this FastAPI process never does — so reading
        # the flag here always reported "unavailable" regardless of whether
        # GEE actually works, because the worker's successful init lives in
        # a separate process's memory. initialize_gee() is idempotent (a
        # no-op re-check once already live), so calling it here is cheap.
        gee_live = initialize_gee(
            project_id=settings.GEE_PROJECT_ID,
            service_account=settings.GEE_SERVICE_ACCOUNT,
            credentials_path=settings.GEE_CREDENTIALS_PATH,
            demo_mode=settings.GEE_USE_DEMO_MODE,
        )
    except Exception:
        gee_live = False

    if settings.GEE_USE_DEMO_MODE:
        gee_status = "demo_mode"
    elif gee_live:
        gee_status = "available"
    else:
        gee_status = "unavailable"

    total_fields_result = await db.execute(text("SELECT COUNT(*) FROM fields"))
    total_fields = total_fields_result.scalar_one() or 0

    all_field_ids_result = await db.execute(text("SELECT id FROM fields"))
    all_field_ids = [row[0] for row in all_field_ids_result.all()]

    repo = SatelliteRepository(db)
    latest_by_field = await repo.get_latest_per_field(all_field_ids) if all_field_ids else {}

    today = _date.today()
    stale_count = 0
    for obs in latest_by_field.values():
        if (today - obs.observation_date).days > STALE_THRESHOLD_DAYS:
            stale_count += 1

    fields_with_observations = len(latest_by_field)
    fields_without_observations = total_fields - fields_with_observations

    return PipelineHealthResponse(
        gee_status=gee_status,
        demo_mode=settings.GEE_USE_DEMO_MODE,
        total_fields=total_fields,
        fields_with_observations=fields_with_observations,
        fields_without_observations=fields_without_observations,
        stale_fields_count=stale_count,
        stale_threshold_days=STALE_THRESHOLD_DAYS,
    ).model_dump()


@router.get("/config")
async def get_config(current_user: User = Depends(require_admin)) -> dict:
    """
    Non-secret operational configuration, for the admin Settings page.
    All values are set via environment variables at process start — changing
    one requires editing .env and restarting the backend, there is no
    in-app save. Only an explicit whitelist is returned; never dump the
    full settings object, which also holds SECRET_KEY, DATABASE_URL, and
    third-party API keys.
    """
    return {
        "note": (
            "Configured via environment variables. Changing a value requires "
            "editing .env and restarting the backend."
        ),
        "app": {
            "version": settings.APP_VERSION,
            "environment": settings.APP_ENV,
            "demo_mode": settings.DEMO_MODE,
        },
        "satellite": {
            "gee_demo_mode": settings.GEE_USE_DEMO_MODE,
            "max_cloud_percentage": settings.MAX_CLOUD_PERCENTAGE,
            "min_observations_for_baseline": settings.MIN_OBSERVATIONS_FOR_BASELINE,
        },
        "weather": {
            "provider": settings.WEATHER_PROVIDER,
        },
        "anomaly_thresholds": {
            "mild": settings.ANOMALY_Z_THRESHOLD_MILD,
            "moderate": settings.ANOMALY_Z_THRESHOLD_MODERATE,
            "severe": settings.ANOMALY_Z_THRESHOLD_SEVERE,
        },
        "health_score_bands": {
            "excellent_min": settings.HEALTH_SCORE_EXCELLENT_MIN,
            "good_min": settings.HEALTH_SCORE_GOOD_MIN,
            "watch_min": settings.HEALTH_SCORE_WATCH_MIN,
            "at_risk_min": settings.HEALTH_SCORE_AT_RISK_MIN,
        },
        "alerting": {
            "email_enabled": settings.ALERT_EMAIL_ENABLED,
            "sms_enabled": settings.ALERT_SMS_ENABLED,
            "cooldown_days": settings.ALERT_COOLDOWN_DAYS,
        },
        "recommendations": {
            "knowledge_base_version": settings.KNOWLEDGE_BASE_VERSION,
        },
    }
