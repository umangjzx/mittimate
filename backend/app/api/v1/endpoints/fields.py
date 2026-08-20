"""
Field management endpoints.
"""
from __future__ import annotations

import json
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user, require_officer_or_above
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import JobResponse, PaginatedResponse
from app.schemas.field import FieldCreate, FieldGeoJSON, FieldRead, FieldSummary, FieldUpdate
from app.schemas.job import AnalyzeFieldRequest
from app.services.field_service import FieldService
from app.services.pipeline_service import PipelineService

router = APIRouter(prefix="/fields", tags=["Fields"])


@router.get("", response_model=PaginatedResponse[FieldSummary])
async def list_fields(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    district: Optional[str] = None,
    state: Optional[str] = None,
    crop: Optional[str] = None,
    stress_class: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[FieldSummary]:
    """
    List all fields accessible to the current user.
    Farmers only see their own fields.
    Officers/Admins see all.
    """
    svc = FieldService(db)
    return await svc.list_fields(
        user=current_user,
        page=page,
        page_size=page_size,
        district=district,
        state=state,
        crop=crop,
        stress_class=stress_class,
        search=search,
    )


@router.post("", response_model=FieldRead, status_code=status.HTTP_201_CREATED)
async def create_field(
    payload: FieldCreate,
    current_user: User = Depends(require_officer_or_above),
    db: AsyncSession = Depends(get_db),
) -> FieldRead:
    svc = FieldService(db)
    return await svc.create_field(payload, created_by=current_user)


@router.get("/districts", response_model=List[str])
async def list_distinct_districts(
    state: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[str]:
    """Return a sorted list of distinct district names that have fields."""
    from app.repositories.field_repo import FieldRepository
    repo = FieldRepository(db)
    return await repo.list_distinct_districts(state=state)


@router.get("/geojson", response_model=FieldGeoJSON)
async def get_fields_geojson(
    district: Optional[str] = None,
    state: Optional[str] = None,
    crop: Optional[str] = None,
    stress_class: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FieldGeoJSON:
    """GeoJSON FeatureCollection for map rendering, with each feature's latest stress class."""
    svc = FieldService(db)
    return await svc.get_fields_geojson(
        user=current_user, district=district, state=state, crop=crop, stress_class=stress_class
    )


@router.get("/{field_id}", response_model=FieldRead)
async def get_field(
    field_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FieldRead:
    svc = FieldService(db)
    return await svc.get_field_read(field_id, current_user)


@router.patch("/{field_id}", response_model=FieldRead)
async def update_field(
    field_id: UUID,
    payload: FieldUpdate,
    current_user: User = Depends(require_officer_or_above),
    db: AsyncSession = Depends(get_db),
) -> FieldRead:
    svc = FieldService(db)
    return await svc.update_field(field_id, payload, current_user)


@router.delete("/{field_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_field(
    field_id: UUID,
    current_user: User = Depends(require_officer_or_above),
    db: AsyncSession = Depends(get_db),
) -> None:
    svc = FieldService(db)
    await svc.delete_field(field_id, current_user)


@router.post("/{field_id}/analyze", response_model=JobResponse)
async def trigger_analysis(
    field_id: UUID,
    payload: AnalyzeFieldRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    """
    Trigger full pipeline: satellite acquisition → features → stress analysis → recommendation.
    Returns a job_id to poll for progress.
    """
    svc = FieldService(db)
    await svc.get_field_authorized(field_id, current_user)

    pipeline_svc = PipelineService(db)
    job = await pipeline_svc.queue_full_pipeline(
        field_id=field_id,
        requested_by=current_user.id,
        payload=payload,
    )
    return JobResponse(
        job_id=job.id,
        status=job.status.value,
        message=f"Analysis queued. Poll /api/v1/jobs/{job.id} for progress.",
    )


@router.get("/{field_id}/health", response_model=None)
async def get_field_health(
    field_id: UUID,
    history: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Latest health score and stress prediction for a field.
    Pass history=true to get every StressPrediction row instead
    (most recent first), for a full stress timeline.
    """
    from app.services.health_service import HealthService
    svc = FieldService(db)
    await svc.get_field_authorized(field_id, current_user)
    health_svc = HealthService(db)
    if history:
        return await health_svc.get_stress_history(field_id)
    return await health_svc.get_field_health_overview(field_id)


@router.get("/{field_id}/timeseries", response_model=None)
async def get_timeseries(
    field_id: UUID,
    days: int = Query(90, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Satellite index time series for chart rendering."""
    from app.schemas.health import TimeSeriesResponse
    from app.services.health_service import HealthService
    svc = FieldService(db)
    await svc.get_field_authorized(field_id, current_user)
    health_svc = HealthService(db)
    return await health_svc.get_timeseries(field_id, days=days)


@router.get("/{field_id}/recommendations", response_model=None)
async def get_recommendations(
    field_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Current ranked intercropping recommendations for a field."""
    from app.schemas.health import RecommendationResponse
    from app.services.recommendation_service import RecommendationService
    svc = FieldService(db)
    await svc.get_field_authorized(field_id, current_user)
    rec_svc = RecommendationService(db)
    return await rec_svc.get_recommendations(field_id)


@router.post("/{field_id}/recommend", response_model=JobResponse)
async def trigger_recommendation(
    field_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    """Explicitly trigger recommendation engine for a field."""
    svc = FieldService(db)
    await svc.get_field_authorized(field_id, current_user)
    pipeline_svc = PipelineService(db)
    job = await pipeline_svc.queue_recommendation(field_id, current_user.id)
    return JobResponse(job_id=job.id, status=job.status.value)


@router.get("/{field_id}/observations", response_model=None)
async def list_observations(
    field_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    source: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Paginated raw satellite observations for a field, most recent first."""
    import math
    from app.repositories.satellite_repo import SatelliteRepository
    from app.schemas.health import ObservationRead

    svc = FieldService(db)
    await svc.get_field_authorized(field_id, current_user)

    repo = SatelliteRepository(db)
    offset = (page - 1) * page_size
    observations = await repo.list_for_field(field_id, offset=offset, limit=page_size, source=source)
    total = await repo.get_observation_count(field_id, source=source)
    pages = math.ceil(total / page_size) if page_size > 0 else 1

    return PaginatedResponse[ObservationRead](
        items=[ObservationRead.model_validate(o) for o in observations],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/{field_id}/baseline", response_model=None)
async def get_baseline(
    field_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Historical baseline statistics for a field, per growth period."""
    from app.repositories.satellite_repo import SatelliteRepository
    from app.schemas.health import BaselineRead, FieldBaselineResponse

    svc = FieldService(db)
    await svc.get_field_authorized(field_id, current_user)

    repo = SatelliteRepository(db)
    baselines = await repo.get_baselines_for_field(field_id)

    note = None
    if not baselines:
        note = "No baseline computed yet for this field. Baselines require multiple historical observations."

    return FieldBaselineResponse(
        field_id=field_id,
        baselines=[BaselineRead.model_validate(b) for b in baselines],
        note=note,
    )


@router.get("/{field_id}/report")
async def generate_report(
    field_id: UUID,
    format: str = Query("json", pattern="^(json|pdf|html|csv|geojson|geotiff)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate a field report in the requested format."""
    from app.services.report_service import ReportService
    svc = FieldService(db)
    await svc.get_field_authorized(field_id, current_user)
    report_svc = ReportService(db)
    return await report_svc.generate(field_id, format=format)


@router.get("/{field_id}/ai-insight")
async def get_ai_insight(
    field_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    AI-generated plain-language narrative ABOUT this field's already-computed
    real numbers (health score, stress class, NDVI, weather, recommendations).
    The model never generates the numbers themselves — only prose describing
    them. Returns available=false with a reason if no API key is configured
    or the request fails; never errors the page.
    """
    from app.services.ai_narrative_service import get_field_narrative
    from app.services.health_service import HealthService
    from app.services.recommendation_service import RecommendationService

    svc = FieldService(db)
    await svc.get_field_authorized(field_id, current_user)

    health_svc = HealthService(db)
    overview = await health_svc.get_field_health_overview(field_id)

    rec_svc = RecommendationService(db)
    recs = await rec_svc.get_recommendations(field_id)
    top_recommendations = [r.recommended_crop for r in recs.recommendations[:3]]

    real_data = {
        "field_name": overview.field_name,
        "crop": overview.crop,
        "health_score": overview.health_score,
        "stress_class": overview.stress_class.value if overview.stress_class else None,
        "stress_driver": overview.stress_driver.value if overview.stress_driver else None,
        "confidence": overview.confidence,
        "latest_ndvi": overview.latest_ndvi,
        "ndvi_trend": overview.ndvi_trend,
        "rainfall_anomaly_pct": overview.rainfall_anomaly_pct,
        "data_quality_pct": overview.data_quality_pct,
        "top_recommendations": top_recommendations,
    }

    result = await get_field_narrative(real_data)
    result["based_on"] = real_data
    return result
