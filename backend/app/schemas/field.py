"""
Field management schemas.
GeoJSON geometry is passed as a plain dict — PostGIS handles the rest.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.field import FieldStatus, Season


class GeometryInput(BaseModel):
    """GeoJSON Polygon geometry."""
    type: str = Field(..., pattern="^Polygon$")
    coordinates: List[Any]

    @field_validator("coordinates")
    @classmethod
    def validate_ring(cls, v: list) -> list:
        if not v or not v[0] or len(v[0]) < 4:
            raise ValueError("Polygon must have at least 4 coordinate pairs in the exterior ring.")
        return v


class FieldCreate(BaseModel):
    farmer_id: UUID
    field_name: str = Field(..., min_length=1, max_length=255)
    geometry: GeometryInput
    crop: Optional[str] = Field(None, max_length=100)
    crop_variety: Optional[str] = Field(None, max_length=100)
    sowing_date: Optional[date] = None
    season: Optional[Season] = None
    district: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    taluka: Optional[str] = Field(None, max_length=100)
    village: Optional[str] = Field(None, max_length=100)
    soil_type: Optional[str] = Field(None, max_length=100)
    soil_texture: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = None


class FieldUpdate(BaseModel):
    field_name: Optional[str] = Field(None, min_length=1, max_length=255)
    crop: Optional[str] = Field(None, max_length=100)
    crop_variety: Optional[str] = Field(None, max_length=100)
    sowing_date: Optional[date] = None
    season: Optional[Season] = None
    soil_type: Optional[str] = Field(None, max_length=100)
    status: Optional[FieldStatus] = None
    notes: Optional[str] = None


class FieldRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    farmer_id: UUID
    field_name: str
    geometry: Optional[Dict[str, Any]] = None  # GeoJSON representation
    area_ha: Optional[float] = None
    centroid_lat: Optional[float] = None
    centroid_lon: Optional[float] = None
    crop: Optional[str] = None
    crop_variety: Optional[str] = None
    sowing_date: Optional[date] = None
    season: Optional[Season] = None
    district: Optional[str] = None
    state: Optional[str] = None
    taluka: Optional[str] = None
    village: Optional[str] = None
    soil_type: Optional[str] = None
    status: FieldStatus
    is_demo: bool
    created_at: datetime
    updated_at: datetime


class FieldSummary(BaseModel):
    """Lightweight field summary for list views."""
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    field_name: str
    crop: Optional[str] = None
    area_ha: Optional[float] = None
    district: Optional[str] = None
    state: Optional[str] = None
    centroid_lat: Optional[float] = None
    centroid_lon: Optional[float] = None
    status: FieldStatus
    # Latest health data (joined)
    latest_health_score: Optional[float] = None
    latest_stress_class: Optional[str] = None
    latest_prediction_date: Optional[date] = None


class FieldGeoJSON(BaseModel):
    """GeoJSON FeatureCollection representation for map rendering."""
    type: str = "FeatureCollection"
    features: List[Dict[str, Any]]
