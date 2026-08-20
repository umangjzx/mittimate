"""
Stress predictions and recommendation models.
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text, JSON, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin


class StressClass(str, enum.Enum):
    HEALTHY = "HEALTHY"
    MILD_STRESS = "MILD_STRESS"
    MODERATE_STRESS = "MODERATE_STRESS"
    SEVERE_STRESS = "SEVERE_STRESS"
    NO_DATA = "NO_DATA"


class StressDriver(str, enum.Enum):
    WATER_STRESS = "WATER_STRESS"
    NUTRIENT_STRESS = "NUTRIENT_STRESS"
    POSSIBLE_PEST_DISEASE = "POSSIBLE_PEST_DISEASE"
    POOR_ESTABLISHMENT = "POOR_ESTABLISHMENT"
    GENERAL_VIGOR_DECLINE = "GENERAL_VIGOR_DECLINE"
    UNKNOWN = "UNKNOWN"
    NONE = "NONE"


class PredictionMethod(str, enum.Enum):
    RULE_BASED = "RULE_BASED"
    RANDOM_FOREST = "RANDOM_FOREST"
    GRADIENT_BOOST = "GRADIENT_BOOST"
    DEMO = "DEMO"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class StressPrediction(UUIDMixin, Base):
    """
    One stress assessment for one field on one date.
    Records complete prediction provenance: method, version, evidence.
    """

    __tablename__ = "stress_predictions"

    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("fields.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    prediction_date: Mapped[object] = mapped_column(Date, nullable=False, index=True)

    # Core prediction
    stress_class: Mapped[StressClass] = mapped_column(
        Enum(StressClass, name="stress_class", create_type=False), nullable=False, index=True
    )
    stress_driver: Mapped[StressDriver] = mapped_column(
        Enum(StressDriver, name="stress_driver", create_type=False), default=StressDriver.UNKNOWN, nullable=False
    )
    severity_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    health_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Anomaly evidence
    ndvi_z_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ndmi_z_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ndre_z_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ndvi_change_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ndvi_consecutive_declines: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # SHAP / explanation
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    explanation_structured: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    feature_importances: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Provenance
    prediction_method: Mapped[PredictionMethod] = mapped_column(
        Enum(PredictionMethod, name="prediction_method", create_type=False),
        default=PredictionMethod.RULE_BASED,
        nullable=False,
    )
    model_version: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    feature_version: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    observation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("satellite_observations.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_demo: Mapped[bool] = mapped_column(default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    field: Mapped["Field"] = relationship("Field", back_populates="stress_predictions")

    def __repr__(self) -> str:
        return (
            f"<StressPrediction field={self.field_id} "
            f"date={self.prediction_date} class={self.stress_class}>"
        )


class Recommendation(UUIDMixin, TimestampMixin, Base):
    """
    Ranked intercropping recommendation for a field.
    Every recommendation stores its complete agronomic rationale.
    """

    __tablename__ = "recommendations"

    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("fields.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    current_crop: Mapped[str] = mapped_column(String(100), nullable=False)
    recommended_crop: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 = best
    compatibility_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Rationale
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reason_structured: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    expected_benefits: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    stress_alignment_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Score breakdown for transparency
    score_breakdown: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Provenance
    knowledge_base_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    model_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    stress_prediction_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("stress_predictions.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_demo: Mapped[bool] = mapped_column(default=False, nullable=False)

    field: Mapped["Field"] = relationship("Field", back_populates="recommendations")

    def __repr__(self) -> str:
        return f"<Recommendation field={self.field_id} rank={self.rank} crop={self.recommended_crop}>"


class AgronomicRule(UUIDMixin, TimestampMixin, Base):
    """
    Structured agronomic knowledge base entry for a crop pair.
    Source-referenced and versioned.
    """

    __tablename__ = "agronomic_rules"

    current_crop: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    companion_crop: Mapped[str] = mapped_column(String(100), nullable=False, index=True)

    # Compatibility dimensions — all 0.0–1.0
    water_compatibility: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nitrogen_benefit: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    root_complementarity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    canopy_compatibility: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pest_benefit: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    soil_compatibility: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    drought_tolerance: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    light_compatibility: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    overall_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Context constraints
    suitable_seasons: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    suitable_soil_types: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    suitable_regions: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    min_rainfall_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_rainfall_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Notes and provenance
    agronomic_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_reference: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # peer_reviewed | expert | extension | traditional
    source_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    knowledge_base_version: Mapped[str] = mapped_column(
        String(20), default="1.0.0", nullable=False
    )
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    def __repr__(self) -> str:
        return (
            f"<AgronomicRule {self.current_crop}+{self.companion_crop} "
            f"score={self.overall_score}>"
        )
