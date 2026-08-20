"""
Background processing job tracking and alert models.
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, String, Text, JSON, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin


class JobStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class JobType(str, enum.Enum):
    SATELLITE_ACQUISITION = "SATELLITE_ACQUISITION"
    FEATURE_ENGINEERING = "FEATURE_ENGINEERING"
    STRESS_ANALYSIS = "STRESS_ANALYSIS"
    RECOMMENDATION = "RECOMMENDATION"
    FULL_PIPELINE = "FULL_PIPELINE"
    REPORT_GENERATION = "REPORT_GENERATION"
    BASELINE_COMPUTATION = "BASELINE_COMPUTATION"
    DEMO_PIPELINE = "DEMO_PIPELINE"


class ProcessingJob(UUIDMixin, Base):
    """
    Tracks all background processing jobs.
    Frontend polls this to show meaningful progress messages.
    """

    __tablename__ = "processing_jobs"

    field_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("fields.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    requested_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    job_type: Mapped[JobType] = mapped_column(
        Enum(JobType, name="job_type", create_type=False), nullable=False, index=True
    )
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, name="job_status", create_type=False),
        default=JobStatus.QUEUED,
        nullable=False,
        index=True,
    )

    # Progress tracking
    progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_step: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    step_messages: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # Timing
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Result
    result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_traceback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Celery correlation
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    log_entries: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    field: Mapped[Optional["Field"]] = relationship("Field", back_populates="jobs")

    def __repr__(self) -> str:
        return f"<ProcessingJob id={self.id} type={self.job_type} status={self.status}>"


class Alert(UUIDMixin, Base):
    """
    Configurable field-level alerts with deduplication and cooldown.
    """

    __tablename__ = "alerts"

    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("fields.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alert_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(50), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    is_read: Mapped[bool] = mapped_column(default=False, nullable=False, index=True)
    is_sent: Mapped[bool] = mapped_column(default=False, nullable=False)
    sent_channels: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    field: Mapped["Field"] = relationship("Field", back_populates="alerts")


class ModelVersion(UUIDMixin, TimestampMixin, Base):
    """
    Registry of all trained ML model versions.
    Required for prediction reproducibility and audit trail.
    """

    __tablename__ = "model_versions"

    model_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    training_date: Mapped[Optional[object]] = mapped_column(
        DateTime(timezone=False), nullable=True
    )
    dataset_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    feature_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    metrics: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    artifact_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    # active | archived | deprecated
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(default=False, nullable=False)

    def __repr__(self) -> str:
        return f"<ModelVersion {self.model_name} v{self.version} [{self.status}]>"
