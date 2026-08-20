"""
Recommendation engine Celery task.
"""
from __future__ import annotations

import asyncio
from uuid import UUID

from app.workers.celery_app import celery_app
from app.core.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(bind=True, name="app.workers.tasks.recommendation.run_recommendation")
def run_recommendation(self, job_id: str, field_id: str):
    asyncio.run(_run_with_engine_cleanup(UUID(job_id), UUID(field_id)))


async def _run_with_engine_cleanup(job_id: UUID, field_id: UUID) -> None:
    """See pipeline.py's _run_with_engine_cleanup for why this dispose is needed."""
    from app.core.database import engine as db_engine

    try:
        await _run_recommendation_async(job_id, field_id)
    finally:
        await db_engine.dispose()


async def _run_recommendation_async(job_id: UUID, field_id: UUID):
    from app.core.database import AsyncSessionLocal
    from app.repositories.job_repo import JobRepository
    from app.models.job import JobStatus

    async with AsyncSessionLocal() as db:
        job_repo = JobRepository(db)
        try:
            await job_repo.update_status(job_id, JobStatus.RUNNING, progress_pct=10)

            from recommendation.rules.engine import RecommendationEngine
            engine = RecommendationEngine(db)
            await engine.run(field_id)

            await job_repo.update_status(job_id, JobStatus.COMPLETED, progress_pct=100)
            await db.commit()
        except Exception as exc:
            await db.rollback()
            logger.error("recommendation_failed", job_id=str(job_id), error=str(exc))
            await job_repo.update_status(job_id, JobStatus.FAILED, error_message=str(exc))
            await db.commit()
            raise
