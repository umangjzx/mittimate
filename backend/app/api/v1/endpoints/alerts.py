"""
Alerts endpoints.

GET  /api/v1/alerts                — list all alerts (paginated, filterable by unread)
GET  /api/v1/alerts/unread-count   — unread count for sidebar badge
PATCH /api/v1/alerts/{id}/read     — mark one alert as read
POST  /api/v1/alerts/mark-all-read — mark all as read for current user
"""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.job import Alert
from app.models.field import Field
from app.models.user import User, UserRole
from app.schemas.alert import AlertRead, AlertsResponse

router = APIRouter(prefix="/alerts", tags=["Alerts"])

# Read state is shared by everyone who can see an alert, and anyone can
# self-register as a VIEWER, so viewers may look but not change it.
require_alert_writer = require_roles(*(r for r in UserRole if r != UserRole.VIEWER))


@router.get("", response_model=AlertsResponse)
async def list_alerts(
    unread: bool = Query(False, description="Return only unread alerts"),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AlertsResponse:
    """List alerts accessible to the current user, most recent first."""
    # Farmers see alerts only for their own fields
    field_filter = await _build_field_filter(db, current_user)

    q = select(Alert, Field.field_name).join(
        Field, Field.id == Alert.field_id, isouter=True
    )
    if field_filter is not None:
        q = q.where(Alert.field_id.in_(field_filter))
    if unread:
        q = q.where(Alert.is_read.is_(False))

    # Unread count
    count_q = select(func.count(Alert.id))
    if field_filter is not None:
        count_q = count_q.where(Alert.field_id.in_(field_filter))
    count_q = count_q.where(Alert.is_read.is_(False))
    unread_count = (await db.execute(count_q)).scalar_one() or 0

    # Total count
    total_q = select(func.count(Alert.id))
    if field_filter is not None:
        total_q = total_q.where(Alert.field_id.in_(field_filter))
    if unread:
        total_q = total_q.where(Alert.is_read.is_(False))
    total = (await db.execute(total_q)).scalar_one() or 0

    # Paginated results
    offset = (page - 1) * page_size
    q = q.order_by(Alert.created_at.desc()).offset(offset).limit(page_size)
    rows = (await db.execute(q)).all()

    items = []
    for row in rows:
        alert_obj = row[0]
        fname = row[1] if len(row) > 1 else None
        a = AlertRead.model_validate(alert_obj)
        a.field_name = fname
        items.append(a)

    return AlertsResponse(items=items, total=total, unread=unread_count)


@router.get("/unread-count")
async def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Returns {count: N} for the sidebar badge."""
    field_filter = await _build_field_filter(db, current_user)
    q = select(func.count(Alert.id)).where(Alert.is_read.is_(False))
    if field_filter is not None:
        q = q.where(Alert.field_id.in_(field_filter))
    count = (await db.execute(q)).scalar_one() or 0
    return {"count": count}


@router.patch("/{alert_id}/read", status_code=200)
async def mark_read(
    alert_id: UUID,
    current_user: User = Depends(require_alert_writer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Mark a single alert as read."""
    q = select(Alert).where(Alert.id == alert_id)
    field_filter = await _build_field_filter(db, current_user)
    if field_filter is not None:
        q = q.where(Alert.field_id.in_(field_filter))
    alert = (await db.execute(q)).scalar_one_or_none()
    if not alert:
        # Same answer for someone else's alert, so its existence is not revealed
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.is_read = True
    await db.flush()
    return {"success": True}


@router.post("/mark-all-read", status_code=200)
async def mark_all_read(
    current_user: User = Depends(require_alert_writer),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Mark all unread alerts as read for the current user's accessible fields."""
    field_filter = await _build_field_filter(db, current_user)
    stmt = update(Alert).where(Alert.is_read.is_(False)).values(is_read=True)
    if field_filter is not None:
        stmt = stmt.where(Alert.field_id.in_(field_filter))
    result = await db.execute(stmt)
    await db.flush()
    return {"updated": result.rowcount}


# ---- helpers ----

async def _build_field_filter(db: AsyncSession, user: User):
    """For FARMER role: return list of their own field IDs. For others: None (all)."""
    if user.role == UserRole.FARMER:
        if not user.farmer:
            return []
        result = await db.execute(
            select(Field.id).where(Field.farmer_id == user.farmer.id)
        )
        return [row[0] for row in result.all()]
    return None
