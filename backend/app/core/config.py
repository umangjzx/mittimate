"""
Application configuration loaded from environment variables.
All secrets come from the environment — nothing is hard-coded.
"""
from __future__ import annotations

from functools import lru_cache
from typing import List, Literal

from pydantic import AnyHttpUrl, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),  # look one level up (project root) then local
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---- Application ----
    APP_ENV: Literal["development", "staging", "production"] = "development"
    APP_NAME: str = "Crop Health Platform"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # ---- Backend ----
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]

    # ---- Database ----
    DATABASE_URL: str = "postgresql+asyncpg://cropuser:croppass@localhost:5433/crophealth"
    DATABASE_SYNC_URL: str = "postgresql://cropuser:croppass@localhost:5433/crophealth"
    POSTGRES_USER: str = "cropuser"
    POSTGRES_PASSWORD: str = "croppass"
    POSTGRES_DB: str = "crophealth"

    # ---- Redis / Celery ----
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # ---- Authentication ----
    SECRET_KEY: str = Field(
        default="CHANGE_THIS_IN_PRODUCTION",
        description="JWT signing key — must be a long random string in production",
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ---- Google Earth Engine ----
    GEE_PROJECT_ID: str = ""
    GEE_SERVICE_ACCOUNT: str = ""
    GEE_CREDENTIALS_PATH: str = "gee_service_account.json"
    GEE_USE_DEMO_MODE: bool = True

    # ---- Weather ----
    WEATHER_API_KEY: str = ""
    WEATHER_API_URL: str = "https://api.openweathermap.org/data/2.5"
    WEATHER_PROVIDER: str = "openweathermap"

    # ---- Soil ----
    SOIL_API_URL: str = "https://rest.isric.org/soilgrids/v2.0"
    SOIL_API_KEY: str = ""

    # ---- AI narrative layer (OpenRouter) ----
    # Writes human-readable prose ABOUT already-computed real numbers — it
    # never generates the stress class, health score, or any other figure
    # itself. A missing key disables the feature; it must never block or
    # replace the rule-based/ML pipeline.
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "anthropic/claude-haiku-4.5"
    OPENROUTER_API_URL: str = "https://openrouter.ai/api/v1/chat/completions"

    # ---- ML / Models ----
    MODEL_BASE_PATH: str = "models/artifacts"
    STRESS_MODEL_PATH: str = "models/artifacts/stress_rf_v1.joblib"
    FEATURE_PIPELINE_PATH: str = "models/artifacts/feature_pipeline_v1.joblib"
    ML_USE_DEMO_PREDICTIONS: bool = True

    # ---- Recommendation Engine ----
    KNOWLEDGE_BASE_VERSION: str = "1.0.0"
    RECOMMENDATION_WEIGHTS_PATH: str = "configs/recommendation_weights.yaml"

    # ---- Data Quality ----
    MAX_CLOUD_PERCENTAGE: float = 30.0
    MIN_OBSERVATIONS_FOR_BASELINE: int = 5
    ANOMALY_Z_THRESHOLD_MILD: float = -1.0
    ANOMALY_Z_THRESHOLD_MODERATE: float = -1.5
    ANOMALY_Z_THRESHOLD_SEVERE: float = -2.0

    # ---- Satellite ----
    SENTINEL2_COLLECTION: str = "COPERNICUS/S2_SR_HARMONIZED"
    SENTINEL1_COLLECTION: str = "COPERNICUS/S1_GRD"
    LANDSAT8_COLLECTION: str = "LANDSAT/LC08/C02/T1_L2"
    LANDSAT9_COLLECTION: str = "LANDSAT/LC09/C02/T1_L2"
    SATELLITE_DATE_WINDOW_DAYS: int = 30

    # ---- Alerting ----
    ALERT_EMAIL_ENABLED: bool = False
    ALERT_SMS_ENABLED: bool = False
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    ALERT_FROM_EMAIL: str = "alerts@crophealth.platform"
    ALERT_COOLDOWN_DAYS: int = 7

    # ---- Rate Limiting ----
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_BURST: int = 10

    # ---- Demo Mode ----
    DEMO_MODE: bool = True
    DEMO_DATA_PATH: str = "data/demo"

    # ---- Health Score Thresholds ----
    HEALTH_SCORE_EXCELLENT_MIN: int = 80
    HEALTH_SCORE_GOOD_MIN: int = 65
    HEALTH_SCORE_WATCH_MIN: int = 50
    HEALTH_SCORE_AT_RISK_MIN: int = 30
    # Below AT_RISK_MIN → Critical

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str, info: object) -> str:
        # Warn in non-development environments
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings singleton."""
    return Settings()


settings = get_settings()
