"""
Alert repository.
"""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Alert


class AlertRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_most_recent_by_type(
        self,
        field_id: UUID,
        alert_type: str,
    ) -> Optional[Alert]:
        """Most recent alert of this type for this field, regardless of age."""
        q = (
            select(Alert)
            .where(and_(Alert.field_id == field_id, Alert.alert_type == alert_type))
            .order_by(desc(Alert.created_at))
            .limit(1)
        )
        result = await self.db.execute(q)
        return result.scalar_one_or_none()

    async def create(
        self,
        field_id: UUID,
        alert_type: str,
        severity: str,
        message: str,
        details: Optional[dict] = None,
    ) -> Alert:
        alert = Alert(
            field_id=field_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            details=details,
            is_read=False,
            is_sent=False,
        )
        self.db.add(alert)
        await self.db.flush()
        await self.db.refresh(alert)
        return alert
