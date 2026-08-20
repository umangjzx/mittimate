"""
Scheduled (Celery Beat) tasks.
"""
from __future__ import annotations

import asyncio

from app.workers.celery_app import celery_app
from app.core.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="app.workers.tasks.scheduled.run_daily_pipeline")
def run_daily_pipeline():
    """Run analysis pipeline for all active fields — triggered nightly."""
    asyncio.run(_run_daily_with_engine_cleanup())


async def _run_daily_with_engine_cleanup() -> None:
    """See pipeline.py's _run_with_engine_cleanup for why this dispose is needed."""
    from app.core.database import engine as db_engine

    try:
        await _run_daily()
    finally:
        await db_engine.dispose()


async def _run_daily():
    from app.core.database import AsyncSessionLocal
    from app.models.field import Field, FieldStatus
    from app.models.job import JobType
    from app.repositories.job_repo import JobRepository
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Field.id).where(Field.status == FieldStatus.ACTIVE)
        )
        field_ids = result.scalars().all()
        logger.info("daily_pipeline_start", field_count=len(field_ids))

        # Each field gets a real ProcessingJob row, same as a manually
        # triggered analysis — run_full_pipeline requires a genuine job UUID
        # to record progress against (it previously received the literal
        # string "scheduled", which crashed UUID(job_id) before the task
        # even started).
        job_repo = JobRepository(db)
        for field_id in field_ids:
            job = await job_repo.create(job_type=JobType.FULL_PIPELINE, field_id=field_id)
            from app.workers.tasks.pipeline import run_full_pipeline
            task = run_full_pipeline.apply_async(
                kwargs={"job_id": str(job.id), "field_id": str(field_id)},
                queue="satellite",
            )
            job.celery_task_id = task.id

        await db.commit()


@celery_app.task(name="app.workers.tasks.scheduled.update_all_baselines")
def update_all_baselines():
    """Recompute historical baselines weekly."""
    logger.info("baseline_update_scheduled")
    # Phase 3 implementation
