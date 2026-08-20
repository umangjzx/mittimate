"""
Celery application instance and configuration.
"""
from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "crop_health",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks.pipeline",
        "app.workers.tasks.recommendation",
        "app.workers.tasks.scheduled",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,  # process one task at a time for satellite jobs
    task_routes={
        "app.workers.tasks.pipeline.*": {"queue": "satellite"},
        "app.workers.tasks.recommendation.*": {"queue": "ml"},
        "app.workers.tasks.scheduled.*": {"queue": "default"},
    },
    # Scheduled tasks (Celery Beat)
    beat_schedule={
        "daily-pipeline-all-fields": {
            "task": "app.workers.tasks.scheduled.run_daily_pipeline",
            "schedule": crontab(hour=2, minute=0),  # 2 AM UTC daily
        },
        "weekly-baseline-update": {
            "task": "app.workers.tasks.scheduled.update_all_baselines",
            "schedule": crontab(day_of_week=0, hour=3, minute=0),  # Sunday 3 AM
        },
    },
)
