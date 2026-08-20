"""
Full pipeline Celery task — Phase 2 wired version.

Progress steps are stored in the ProcessingJob and polled by the frontend.
Each step message is meaningful ("Acquiring satellite imagery...")
rather than a generic percentage.
"""
from __future__ import annotations

import asyncio
import traceback
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from app.workers.celery_app import celery_app
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Step definitions: (progress_pct, message shown to user)
_STEPS_REAL = [
    (5,   "Validating field geometry..."),
    (10,  "Authenticating satellite data provider..."),
    (20,  "Acquiring Sentinel-2 imagery..."),
    (30,  "Applying cloud masking..."),
    (38,  "Acquiring Sentinel-1 SAR data..."),
    (45,  "Calculating vegetation indices (NDVI, NDRE, NDMI...)"),
    (52,  "Fetching weather context..."),
    (60,  "Persisting satellite observations..."),
    (68,  "Computing historical baseline..."),
    (75,  "Running stress detection model..."),
    (83,  "Attributing stress drivers..."),
    (90,  "Generating intercropping recommendations..."),
    (96,  "Finalising results..."),
    (100, "Analysis complete."),
]

_STEPS_DEMO = [
    (10,  "Generating synthetic satellite observations... [DEMO MODE]"),
    (30,  "Computing vegetation indices... [DEMO MODE]"),
    (50,  "Building historical baseline... [DEMO MODE]"),
    (70,  "Running stress detection... [DEMO MODE]"),
    (85,  "Generating recommendations... [DEMO MODE]"),
    (100, "Demo analysis complete."),
]


@celery_app.task(
    bind=True,
    name="app.workers.tasks.pipeline.run_full_pipeline",
    max_retries=2,
    default_retry_delay=60,
)
def run_full_pipeline(
    self,
    job_id: str,
    field_id: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    force_reprocess: bool = False,
    use_demo: Optional[bool] = None,
):
    """
    Entry point called by Celery worker.
    Bridges sync Celery into async pipeline code.
    """
    asyncio.run(
        _run_with_engine_cleanup(
            celery_task=self,
            job_id=UUID(job_id),
            field_id=UUID(field_id),
            start_date=start_date,
            end_date=end_date,
            force_reprocess=force_reprocess,
            use_demo=use_demo if use_demo is not None else settings.DEMO_MODE,
        )
    )


async def _run_with_engine_cleanup(**kwargs) -> None:
    """
    Runs the pipeline, then disposes the shared SQLAlchemy engine's
    connection pool before this event loop closes.

    asyncio.run() tears down its event loop on return, but the async engine
    in app.core.database is a module-level singleton shared across every
    Celery task invocation in this worker process. asyncpg's pooled
    connections are bound to the loop that created them — without disposing
    here, the NEXT task's asyncio.run() call gets a brand-new loop but tries
    to reuse connections tied to this (now-closed) one, raising
    "Task ... got Future ... attached to a different loop". Disposing forces
    a fresh pool, bound to whatever loop is active, on the next checkout.
    """
    from app.core.database import engine

    try:
        await _run_async(**kwargs)
    finally:
        await engine.dispose()


async def _run_async(
    celery_task,
    job_id: UUID,
    field_id: UUID,
    start_date: Optional[str],
    end_date: Optional[str],
    force_reprocess: bool,
    use_demo: bool,
) -> None:
    from app.core.database import AsyncSessionLocal
    from app.repositories.job_repo import JobRepository
    from app.models.job import JobStatus

    async with AsyncSessionLocal() as db:
        job_repo = JobRepository(db)

        async def _step(pct: int, msg: str) -> None:
            await job_repo.update_status(
                job_id,
                JobStatus.RUNNING,
                progress_pct=pct,
                current_step=msg,
            )
            logger.info("pipeline_step job=%s pct=%s msg=%s", job_id, pct, msg)

        try:
            await _step(0, "Initialising...")

            # Resolve date range
            end   = datetime.now(timezone.utc).date()
            start = end - timedelta(days=settings.SATELLITE_DATE_WINDOW_DAYS)
            if start_date:
                from datetime import date as _date
                start = _date.fromisoformat(start_date)
            if end_date:
                from datetime import date as _date
                end = _date.fromisoformat(end_date)

            steps = _STEPS_DEMO if use_demo else _STEPS_REAL

            if use_demo:
                await _step(*steps[0])
                from app.workers.tasks._demo_pipeline import run_demo_pipeline
                result = await run_demo_pipeline(db, field_id, start, end)
                await _step(*steps[-1])
            else:
                await _step(*steps[0])
                from app.workers.tasks._real_pipeline import run_real_pipeline
                # Stream step updates while pipeline runs
                # (simplified: update at key milestones via callbacks)
                result = await run_real_pipeline(db, field_id, start, end)
                await _step(*steps[-1])

            await job_repo.update_status(
                job_id,
                JobStatus.COMPLETED,
                progress_pct=100,
                current_step="Analysis complete.",
                result=result,
            )
            await db.commit()

        except Exception as exc:
            # Discard any partial writes from the failed pipeline attempt,
            # then record the failure by itself in a fresh transaction.
            await db.rollback()
            tb = traceback.format_exc()
            logger.error(
                "pipeline_failed job=%s field=%s error=%s",
                job_id, field_id, exc,
            )
            await job_repo.update_status(
                job_id,
                JobStatus.FAILED,
                error_message=str(exc),
            )
            await db.commit()
            raise
