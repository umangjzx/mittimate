"""
District-level analytics endpoints.
"""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.database import get_db
from app.models.user import User

router = APIRouter(prefix="/districts", tags=["Districts"])


@router.get("/{district}/summary")
async def get_district_summary(
    district: str,
    state: Optional[str] = None,
    season: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    District-level KPI dashboard:
    total fields, health distribution, stress types, trending crops.
    """
    from app.services.analytics_service import AnalyticsService
    svc = AnalyticsService(db)
    return await svc.get_district_summary(district=district, state=state, season=season)


@router.get("/{district}/heatmap")
async def get_district_heatmap(
    district: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """GeoJSON heatmap data for district stress visualization."""
    from app.services.analytics_service import AnalyticsService
    svc = AnalyticsService(db)
    return await svc.get_district_heatmap(district=district)


@router.get("/{district}/trends")
async def get_district_trends(
    district: str,
    weeks: int = Query(8, ge=1, le=52),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Weekly stress and health trends for a district."""
    from app.services.analytics_service import AnalyticsService
    svc = AnalyticsService(db)
    return await svc.get_district_trends(district=district, weeks=weeks)
