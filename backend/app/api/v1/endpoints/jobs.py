"""
Background job status endpoints.
"""
from __future__ import annotations

from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.job import JobRead
from app.repositories.job_repo import JobRepository

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("/{job_id}", response_model=JobRead)
async def get_job(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobRead:
    """
    Poll a background job for status and progress.
    
    Status values:
    - QUEUED: waiting in queue
    - RUNNING: actively processing  
    - COMPLETED: finished successfully
    - FAILED: error occurred (error_message contains details)
    """
    repo = JobRepository(db)
    job = await repo.get_by_id(job_id)
    if not job:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Job not found.")
    return job
