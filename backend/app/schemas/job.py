"""
Processing job schemas.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.job import JobStatus, JobType


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    field_id: Optional[UUID] = None
    job_type: JobType
    status: JobStatus
    progress_pct: int
    current_step: Optional[str] = None
    step_messages: Optional[List[str]] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    celery_task_id: Optional[str] = None


class AnalyzeFieldRequest(BaseModel):
    start_date: Optional[str] = None  # ISO date string, defaults to 30 days ago
    end_date: Optional[str] = None    # ISO date string, defaults to today
    force_reprocess: bool = False
    use_demo: Optional[bool] = None   # override global demo mode
