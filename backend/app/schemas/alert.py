"""Alert schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    field_id: UUID
    field_name: Optional[str] = None      # populated via join in service
    alert_type: str
    severity: str
    message: str
    details: Optional[Dict[str, Any]] = None
    is_read: bool
    is_sent: bool
    created_at: datetime
    expires_at: Optional[datetime] = None


class AlertsResponse(BaseModel):
    items: List[AlertRead]
    total: int
    unread: int


class OverviewMetrics(BaseModel):
    """Platform-wide KPI summary for the home dashboard."""
    total_fields: int
    healthy: int
    mild_stress: int
    at_risk: int       # moderate_stress + severe_stress
    critical: int      # severe_stress only
    no_data: int
    avg_health_score: Optional[float] = None
    water_stress_pct: Optional[float] = None
    nutrient_stress_pct: Optional[float] = None
