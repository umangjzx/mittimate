"""
Shared Pydantic schema components.
"""
from __future__ import annotations

from typing import Generic, List, Optional, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    pages: int


class ErrorResponse(BaseModel):
    error: str
    message: str
    details: Optional[dict] = None
    path: Optional[str] = None


class SuccessResponse(BaseModel):
    success: bool = True
    message: str = "Operation completed successfully."


class JobResponse(BaseModel):
    job_id: UUID
    status: str
    message: str = "Job queued. Poll /api/v1/jobs/{job_id} for status."


class DataQualityFlag(BaseModel):
    check: str
    passed: bool
    value: Optional[float] = None
    message: Optional[str] = None
