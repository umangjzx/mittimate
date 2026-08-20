"""
Crop health, stress predictions, and recommendations schemas.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.prediction import PredictionMethod, StressClass, StressDriver


# ---- Satellite Observations (raw, paginated) ----

class ObservationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    field_id: UUID
    source: str
    observation_date: date
    cloud_percentage: Optional[float] = None
    data_quality_score: Optional[float] = None
    ndvi: Optional[float] = None
    gndvi: Optional[float] = None
    evi: Optional[float] = None
    savi: Optional[float] = None
    ndre: Optional[float] = None
    ndwi: Optional[float] = None
    ndmi: Optional[float] = None
    vv: Optional[float] = None
    vh: Optional[float] = None
    vh_vv_ratio: Optional[float] = None
    rainfall_mm: Optional[float] = None
    temperature_c: Optional[float] = None
    rainfall_anomaly_pct: Optional[float] = None
    temperature_anomaly_c: Optional[float] = None
    pixel_count: Optional[int] = None
    valid_pixel_pct: Optional[float] = None
    gee_image_id: Optional[str] = None
    is_demo: bool = False
    created_at: datetime


# ---- Historical Baseline ----

class BaselineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    field_id: UUID
    crop: str
    season: str
    growth_period: str
    observation_count: int
    mean_ndvi: Optional[float] = None
    std_ndvi: Optional[float] = None
    p10_ndvi: Optional[float] = None
    p90_ndvi: Optional[float] = None
    mean_ndre: Optional[float] = None
    std_ndre: Optional[float] = None
    mean_ndmi: Optional[float] = None
    std_ndmi: Optional[float] = None
    mean_gndvi: Optional[float] = None
    std_gndvi: Optional[float] = None
    mean_evi: Optional[float] = None
    std_evi: Optional[float] = None
    mean_vh_vv: Optional[float] = None
    std_vh_vv: Optional[float] = None
    baseline_source: str
    is_demo: bool = False
    created_at: datetime
    updated_at: datetime


class FieldBaselineResponse(BaseModel):
    field_id: UUID
    baselines: List[BaselineRead]
    note: Optional[str] = None


# ---- Stress Explanation ----

class EvidencePoint(BaseModel):
    indicator: str
    value: Optional[float] = None
    deviation: Optional[str] = None
    interpretation: str
    weight: Optional[str] = None  # "PRIMARY" | "SUPPORTING" | "CONTEXTUAL"


class StressExplanation(BaseModel):
    stress_level: str
    likely_driver: str
    confidence_pct: Optional[float] = None
    main_evidence: List[EvidencePoint]
    contextual_note: Optional[str] = None
    recommendation_action: Optional[str] = None
    disclaimer: str = (
        "This is an AI-generated remote-sensing assessment and should be verified "
        "through field inspection or an agronomist before making high-impact "
        "agricultural decisions."
    )


# ---- Stress Prediction ----

class StressPredictionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    field_id: UUID
    prediction_date: date
    stress_class: StressClass
    stress_driver: StressDriver
    severity_score: Optional[float] = None
    health_score: Optional[float] = None
    confidence: Optional[float] = None
    ndvi_z_score: Optional[float] = None
    ndmi_z_score: Optional[float] = None
    ndre_z_score: Optional[float] = None
    ndvi_change_pct: Optional[float] = None
    ndvi_consecutive_declines: Optional[int] = None
    explanation: Optional[str] = None
    explanation_structured: Optional[Dict[str, Any]] = None
    feature_importances: Optional[Dict[str, float]] = None
    prediction_method: PredictionMethod
    model_version: Optional[str] = None
    is_demo: bool
    created_at: datetime


class HealthScoreRead(BaseModel):
    """Summary health score for a field."""
    field_id: UUID
    score: float = Field(..., ge=0, le=100)
    category: str  # EXCELLENT | GOOD | WATCH | AT_RISK | CRITICAL
    stress_class: StressClass
    stress_driver: StressDriver
    confidence: Optional[float] = None
    prediction_date: date
    explanation: Optional[StressExplanation] = None
    is_demo: bool = False


# ---- Satellite Time Series ----

class TimeSeriesPoint(BaseModel):
    date: date
    ndvi: Optional[float] = None
    gndvi: Optional[float] = None
    evi: Optional[float] = None
    savi: Optional[float] = None
    ndre: Optional[float] = None
    ndwi: Optional[float] = None
    ndmi: Optional[float] = None
    vv: Optional[float] = None
    vh: Optional[float] = None
    vh_vv_ratio: Optional[float] = None
    rainfall_mm: Optional[float] = None
    temperature_c: Optional[float] = None
    cloud_percentage: Optional[float] = None
    source: str
    is_demo: bool = False


class TimeSeriesResponse(BaseModel):
    field_id: UUID
    crop: Optional[str] = None
    observations: List[TimeSeriesPoint]
    # Historical baseline for overlay
    baseline_mean_ndvi: Optional[float] = None
    baseline_std_ndvi: Optional[float] = None
    count: int
    date_range_start: Optional[date] = None
    date_range_end: Optional[date] = None
    data_quality_note: Optional[str] = None


# ---- Recommendations ----

class RecommendationScoreBreakdown(BaseModel):
    root_complementarity: Optional[float] = None
    nitrogen_benefit: Optional[float] = None
    water_compatibility: Optional[float] = None
    canopy_compatibility: Optional[float] = None
    pest_benefit: Optional[float] = None
    soil_compatibility: Optional[float] = None
    stress_alignment: Optional[float] = None
    drought_tolerance: Optional[float] = None


class RecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    field_id: UUID
    current_crop: str
    recommended_crop: str
    rank: int
    compatibility_score: Optional[float] = None
    confidence: Optional[float] = None
    reason: Optional[str] = None
    reason_structured: Optional[List[str]] = None
    expected_benefits: Optional[str] = None
    stress_alignment_note: Optional[str] = None
    score_breakdown: Optional[Dict[str, float]] = None
    knowledge_base_version: Optional[str] = None
    is_demo: bool
    created_at: datetime


class RecommendationResponse(BaseModel):
    field_id: UUID
    current_crop: Optional[str] = None
    stress_context: Optional[str] = None
    recommendations: List[RecommendationRead]
    not_recommended: Optional[List[Dict[str, str]]] = None
    knowledge_base_version: Optional[str] = None
    disclaimer: str = (
        "Intercropping recommendations are based on agronomic compatibility rules "
        "and current field conditions. Consult a local agronomist before implementation."
    )


# ---- Field Health Overview ----

class FieldHealthOverview(BaseModel):
    field_id: UUID
    field_name: str
    crop: Optional[str] = None
    area_ha: Optional[float] = None
    district: Optional[str] = None
    sowing_date: Optional[date] = None
    growth_stage: Optional[str] = None
    health_score: Optional[float] = None
    health_category: Optional[str] = None
    stress_class: Optional[StressClass] = None
    stress_driver: Optional[StressDriver] = None
    confidence: Optional[float] = None
    latest_observation_date: Optional[date] = None
    latest_ndvi: Optional[float] = None
    ndvi_trend: Optional[str] = None  # IMPROVING | STABLE | DECLINING
    explanation: Optional[StressExplanation] = None
    top_recommendation: Optional[str] = None
    data_quality_pct: Optional[float] = None
    is_demo: bool = False
    # Environmental context (from the latest satellite observation record)
    soil_type: Optional[str] = None
    latest_rainfall_mm: Optional[float] = None
    latest_temperature_c: Optional[float] = None
    rainfall_anomaly_pct: Optional[float] = None
    # Data-source transparency
    latest_source: Optional[str] = None
    latest_cloud_percentage: Optional[float] = None
    gee_image_id: Optional[str] = None
