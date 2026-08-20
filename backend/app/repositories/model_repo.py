"""Model version registry repository."""
from __future__ import annotations
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.job import ModelVersion


class ModelRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_active(self) -> List[ModelVersion]:
        result = await self.db.execute(
            select(ModelVersion).where(ModelVersion.status == "active").order_by(ModelVersion.created_at.desc())
        )
        return result.scalars().all()
