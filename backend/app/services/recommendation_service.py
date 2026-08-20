"""
Recommendation service — retrieves stored recommendations and formats response.
"""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.prediction import Recommendation
from app.schemas.health import RecommendationResponse, RecommendationRead


class RecommendationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_recommendations(self, field_id: UUID) -> RecommendationResponse:
        result = await self.db.execute(
            select(Recommendation)
            .where(Recommendation.field_id == field_id)
            .order_by(Recommendation.created_at.desc(), Recommendation.rank)
            .limit(10)
        )
        recs = result.scalars().all()

        # Return only the latest batch (same created_at group)
        if recs:
            latest_ts = recs[0].created_at
            recs = [r for r in recs if abs((r.created_at - latest_ts).total_seconds()) < 5]

        return RecommendationResponse(
            field_id=field_id,
            current_crop=recs[0].current_crop if recs else None,
            recommendations=[RecommendationRead.model_validate(r) for r in recs],
            knowledge_base_version=recs[0].knowledge_base_version if recs else None,
        )
