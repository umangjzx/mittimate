"""
Processing job repository.
"""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import JobStatus, JobType, ProcessingJob


class JobRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, job_id: UUID) -> Optional[ProcessingJob]:
        result = await self.db.execute(
            select(ProcessingJob).where(ProcessingJob.id == job_id)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        job_type: JobType,
        field_id: Optional[UUID] = None,
        requested_by: Optional[UUID] = None,
    ) -> ProcessingJob:
        job = ProcessingJob(
            job_type=job_type,
            field_id=field_id,
            requested_by=requested_by,
            status=JobStatus.QUEUED,
        )
        self.db.add(job)
        await self.db.flush()
        await self.db.refresh(job)
        return job

    async def update_status(
        self,
        job_id: UUID,
        status: JobStatus,
        progress_pct: int = 0,
        current_step: Optional[str] = None,
        result: Optional[dict] = None,
        error_message: Optional[str] = None,
    ) -> Optional[ProcessingJob]:
        from datetime import datetime, timezone
        job = await self.get_by_id(job_id)
        if not job:
            return None

        job.status = status
        job.progress_pct = progress_pct
        if current_step:
            job.current_step = current_step
        if result:
            job.result = result
        if error_message:
            job.error_message = error_message
        if status == JobStatus.RUNNING and not job.started_at:
            job.started_at = datetime.now(timezone.utc)
        if status in (JobStatus.COMPLETED, JobStatus.FAILED):
            job.completed_at = datetime.now(timezone.utc)

        await self.db.flush()
        await self.db.refresh(job)
        return job
