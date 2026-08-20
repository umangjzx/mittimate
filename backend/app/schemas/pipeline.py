"""
Pipeline health / GEE status schemas.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel


class FieldPipelineStatus(BaseModel):
    field_id: str
    field_name: str
    last_observation_date: Optional[date] = None
    days_since_last_observation: Optional[int] = None
    observation_count: int = 0


class PipelineHealthResponse(BaseModel):
    gee_status: str  # "available" | "unavailable" | "demo_mode"
    demo_mode: bool
    total_fields: int
    fields_with_observations: int
    fields_without_observations: int
    stale_fields_count: int  # no observation in > STALE_THRESHOLD_DAYS days
    stale_threshold_days: int
