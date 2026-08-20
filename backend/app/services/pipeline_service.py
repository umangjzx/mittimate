"""
Pipeline service — queues background processing jobs.
"""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import JobType, ProcessingJob
from app.repositories.job_repo import JobRepository
from app.schemas.job import AnalyzeFieldRequest


class PipelineService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = JobRepository(db)

    async def queue_full_pipeline(
        self,
        field_id: UUID,
        requested_by: UUID,
        payload: AnalyzeFieldRequest,
    ) -> ProcessingJob:
        job = await self.repo.create(
            job_type=JobType.FULL_PIPELINE,
            field_id=field_id,
            requested_by=requested_by,
        )
        # Dispatch to Celery
        try:
            from app.workers.tasks.pipeline import run_full_pipeline
            task = run_full_pipeline.apply_async(
                kwargs={
                    "job_id": str(job.id),
                    "field_id": str(field_id),
                    "start_date": payload.start_date,
                    "end_date": payload.end_date,
                    "force_reprocess": payload.force_reprocess,
                    "use_demo": payload.use_demo,
                },
                queue="satellite",
            )
            job.celery_task_id = task.id
            await self.db.flush()
        except Exception as e:
            # If Celery is not available (dev/testing), log but don't fail
            from app.core.logging import get_logger
            logger = get_logger(__name__)
            logger.warning("celery_dispatch_failed", error=str(e), job_id=str(job.id))

        return job

    async def queue_recommendation(
        self,
        field_id: UUID,
        requested_by: UUID,
    ) -> ProcessingJob:
        job = await self.repo.create(
            job_type=JobType.RECOMMENDATION,
            field_id=field_id,
            requested_by=requested_by,
        )
        try:
            from app.workers.tasks.recommendation import run_recommendation
            task = run_recommendation.apply_async(
                kwargs={"job_id": str(job.id), "field_id": str(field_id)},
                queue="ml",
            )
            job.celery_task_id = task.id
            await self.db.flush()
        except Exception:
            pass
        return job
