"""
Field (farm plot) model with PostGIS geometry.
"""
from __future__ import annotations

import enum
import uuid
from typing import List, Optional

from geoalchemy2 import Geometry
from sqlalchemy import Date, Enum, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin


class Season(str, enum.Enum):
    KHARIF = "KHARIF"
    RABI = "RABI"
    ZAID = "ZAID"
    ANNUAL = "ANNUAL"
    OTHER = "OTHER"


class FieldStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    FALLOW = "FALLOW"
    UNDER_REVIEW = "UNDER_REVIEW"


class Field(UUIDMixin, TimestampMixin, Base):
    """
    A single agricultural field / farm plot.
    Geometry is stored as WGS84 (EPSG:4326) polygon in PostGIS.
    """

    __tablename__ = "fields"

    farmer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("farmers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # PostGIS geometry — polygon in WGS84
    geometry: Mapped[object] = mapped_column(
        Geometry(geometry_type="POLYGON", srid=4326, spatial_index=True),
        nullable=False,
    )

    # Derived (auto-calculated on insert)
    area_ha: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    centroid_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    centroid_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Crop information
    crop: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    crop_variety: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sowing_date: Mapped[Optional[object]] = mapped_column(Date, nullable=True)
    season: Mapped[Optional[Season]] = mapped_column(
        Enum(Season, name="season", create_type=False), nullable=True, index=True
    )

    # Location
    district: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    taluka: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    village: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Soil
    soil_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    soil_texture: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Meta
    status: Mapped[FieldStatus] = mapped_column(
        Enum(FieldStatus, name="field_status", create_type=False),
        default=FieldStatus.ACTIVE,
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Relationships
    farmer: Mapped["Farmer"] = relationship("Farmer", back_populates="fields")
    satellite_observations: Mapped[List["SatelliteObservation"]] = relationship(
        "SatelliteObservation", back_populates="field", order_by="SatelliteObservation.observation_date"
    )
    historical_baselines: Mapped[List["HistoricalBaseline"]] = relationship(
        "HistoricalBaseline", back_populates="field"
    )
    stress_predictions: Mapped[List["StressPrediction"]] = relationship(
        "StressPrediction", back_populates="field", order_by="StressPrediction.prediction_date.desc()"
    )
    recommendations: Mapped[List["Recommendation"]] = relationship(
        "Recommendation", back_populates="field", order_by="Recommendation.created_at.desc()"
    )
    jobs: Mapped[List["ProcessingJob"]] = relationship(
        "ProcessingJob", back_populates="field"
    )
    alerts: Mapped[List["Alert"]] = relationship(
        "Alert", back_populates="field"
    )

    def __repr__(self) -> str:
        return f"<Field id={self.id} name={self.field_name} crop={self.crop}>"
