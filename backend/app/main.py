"""
Crop Health Platform — FastAPI application entry point.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.exceptions import HTTPException

from app.core.config import settings
from app.core.logging import configure_logging
from app.core.exceptions import AppError, app_error_handler, http_exception_handler
from app.api.v1.router import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    configure_logging()
    from app.core.logging import get_logger
    logger = get_logger("startup")

    logger.info(
        "application_starting",
        version=settings.APP_VERSION,
        env=settings.APP_ENV,
        demo_mode=settings.DEMO_MODE,
    )

    # Warn if demo mode is active in non-development environments
    if settings.DEMO_MODE and settings.APP_ENV == "production":
        logger.warning(
            "demo_mode_in_production",
            message="DEMO_MODE is enabled in production. Disable before serving real users.",
        )

    yield  # application running

    logger.info("application_shutdown")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "AI-based Crop Health Monitoring & Intelligent Intercropping Recommendation Platform. "
        "Analyzes multi-temporal satellite imagery to detect crop stress and recommend companion crops."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# ---- Middleware ----

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

# ---- Exception Handlers ----

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(HTTPException, http_exception_handler)

# ---- Routes ----

app.include_router(api_router)


@app.get("/", include_in_schema=False)
async def root():
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "demo_mode": settings.DEMO_MODE,
        "docs": "/docs",
    }
