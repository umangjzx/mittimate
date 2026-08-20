"""
Stress prediction repository.
"""
from __future__ import annotations

from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.prediction import StressPrediction


class PredictionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_latest_per_field(
        self,
        field_ids: Optional[List[UUID]] = None,
    ) -> Dict[UUID, StressPrediction]:
        """
        Return the latest StressPrediction for each field as a dict.

        Ties on prediction_date are broken by created_at via a ROW_NUMBER
        window, so exactly one deterministic row comes back per field
        instead of an arbitrary one from a max-date join.
        """
        base = select(StressPrediction)
        if field_ids:
            base = base.where(StressPrediction.field_id.in_(field_ids))

        row_num = (
            func.row_number()
            .over(
                partition_by=StressPrediction.field_id,
                order_by=(
                    StressPrediction.prediction_date.desc(),
                    StressPrediction.created_at.desc(),
                ),
            )
            .label("rn")
        )
        ranked = base.add_columns(row_num).subquery()
        latest = aliased(StressPrediction, ranked)

        q = select(latest).where(ranked.c.rn == 1)
        result = await self.db.execute(q)
        rows = result.scalars().all()
        return {row.field_id: row for row in rows}

    async def get_field_ids_by_latest_stress_class(
        self,
        stress_class: str,
        field_ids: Optional[List[UUID]] = None,
    ) -> List[UUID]:
        """Field IDs whose most recent StressPrediction matches stress_class."""
        latest_by_field = await self.get_latest_per_field(field_ids)
        return [
            fid for fid, pred in latest_by_field.items()
            if pred.stress_class.value == stress_class
        ]

    async def get_history_for_field(self, field_id: UUID) -> List[StressPrediction]:
        """All StressPrediction rows for a field, most recent first."""
        result = await self.db.execute(
            select(StressPrediction)
            .where(StressPrediction.field_id == field_id)
            .order_by(StressPrediction.prediction_date.desc(), StressPrediction.created_at.desc())
        )
        return result.scalars().all()
