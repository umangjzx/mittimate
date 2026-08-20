"""
Import all models so Alembic and the app can discover them.
"""
from app.models.user import User, Farmer, AuditLog
from app.models.field import Field, Season, FieldStatus
from app.models.satellite import SatelliteObservation, HistoricalBaseline
from app.models.prediction import (
    StressPrediction,
    Recommendation,
    AgronomicRule,
    StressClass,
    StressDriver,
    PredictionMethod,
)
from app.models.job import ProcessingJob, Alert, ModelVersion, JobStatus, JobType

__all__ = [
    "User", "Farmer", "AuditLog",
    "Field", "Season", "FieldStatus",
    "SatelliteObservation", "HistoricalBaseline",
    "StressPrediction", "Recommendation", "AgronomicRule",
    "StressClass", "StressDriver", "PredictionMethod",
    "ProcessingJob", "Alert", "ModelVersion", "JobStatus", "JobType",
]
