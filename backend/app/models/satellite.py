"""
Satellite observations and historical baselines.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import UUIDMixin


class SatelliteObservation(UUIDMixin, Base):
    """
    One satellite observation for one field on one date.
    Stores pre-computed vegetation and moisture indices.

    All index values are None if the observation could not be computed
    (e.g. excessive cloud cover). is_demo=True flags synthetic data.
    """

    __tablename__ = "satellite_observations"
    __table_args__ = (
        UniqueConstraint(
            "field_id", "source", "observation_date",
            name="uq_obs_field_source_date"
        ),
    )

    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("fields.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # SENTINEL2 | SENTINEL1 | LANDSAT8 | LANDSAT9 | DEMO
    source: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    observation_date: Mapped[object] = mapped_column(Date, nullable=False, index=True)
    cloud_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    data_quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Optical indices (Sentinel-2 / Landsat)
    ndvi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gndvi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    savi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ndre: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ndwi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ndmi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # SAR indices (Sentinel-1)
    vv: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vh_vv_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Environmental context at time of observation
    rainfall_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rainfall_anomaly_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    temperature_anomaly_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Pixel statistics (for quality assessment)
    pixel_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    valid_pixel_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Raw data reference for reproducibility
    gee_image_id: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_demo: Mapped[bool] = mapped_column(default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    field: Mapped["Field"] = relationship("Field", back_populates="satellite_observations")

    def __repr__(self) -> str:
        return (
            f"<SatelliteObservation field={self.field_id} "
            f"date={self.observation_date} ndvi={self.ndvi}>"
        )


class HistoricalBaseline(UUIDMixin, Base):
    """
    Statistical baseline for a crop × region × season × growth period.
    Used as the reference distribution for anomaly z-score detection.
    """

    __tablename__ = "historical_baselines"
    __table_args__ = (
        UniqueConstraint(
            "field_id", "crop", "season", "growth_period",
            name="uq_baseline_field_crop_season_period"
        ),
    )

    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("fields.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop: Mapped[str] = mapped_column(String(100), nullable=False)
    season: Mapped[str] = mapped_column(String(50), nullable=False)
    growth_period: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g. "weeks_4_8"
    observation_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # NDVI statistics
    mean_ndvi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    std_ndvi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    p10_ndvi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    p90_ndvi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # NDRE statistics
    mean_ndre: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    std_ndre: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # NDMI statistics
    mean_ndmi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    std_ndmi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # GNDVI statistics
    mean_gndvi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    std_gndvi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # EVI statistics
    mean_evi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    std_evi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # VH/VV statistics
    mean_vh_vv: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    std_vh_vv: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # computed | regional | demo
    baseline_source: Mapped[str] = mapped_column(String(50), default="computed", nullable=False)
    is_demo: Mapped[bool] = mapped_column(default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    field: Mapped["Field"] = relationship("Field", back_populates="historical_baselines")
