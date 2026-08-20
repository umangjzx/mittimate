"""
Alert service — deduplicated, cooldown-gated alert creation.

An alert of a given (field, alert_type) is never created twice within the
cooldown window (default settings.ALERT_COOLDOWN_DAYS). This prevents the
pipeline from spamming a field with a fresh alert every time it re-runs
while the same condition persists.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

ALERT_TYPE_STRESS_DETECTED = "STRESS_DETECTED"
ALERT_TYPE_HEALTH_DECLINE = "HEALTH_DECLINE"
ALERT_TYPE_NDVI_CONSECUTIVE_DECLINE = "NDVI_CONSECUTIVE_DECLINE"

# Health-score drop (points) between consecutive predictions that warrants an alert.
HEALTH_DECLINE_THRESHOLD = 15.0
# Consecutive NDVI declines that warrant an alert on their own, independent of stress class.
NDVI_DECLINE_ALERT_THRESHOLD = 3


# ---------------------------------------------------------------------------
# Pure helper — no DB / framework dependencies
# ---------------------------------------------------------------------------

def is_alert_suppressed(
    last_created_at: Optional[datetime],
    now: datetime,
    cooldown_days: int,
) -> bool:
    """
    True if a new alert of this type should be suppressed because one already
    fired within the cooldown window.
    """
    if last_created_at is None:
        return False
    return (now - last_created_at) < timedelta(days=cooldown_days)


class AlertService:
    def __init__(self, db) -> None:  # AsyncSession
        self.db = db
        from app.repositories.alert_repo import AlertRepository
        self.repo = AlertRepository(db)

    async def create_alert_if_needed(
        self,
        field_id: UUID,
        alert_type: str,
        severity: str,
        message: str,
        details: Optional[dict] = None,
        cooldown_days: Optional[int] = None,
    ):
        """Create an alert unless one of the same type fired within the cooldown window."""
        cooldown = cooldown_days if cooldown_days is not None else settings.ALERT_COOLDOWN_DAYS
        now = datetime.now(timezone.utc)

        existing = await self.repo.get_most_recent_by_type(field_id, alert_type)
        last_created_at = existing.created_at if existing is not None else None
        if is_alert_suppressed(last_created_at, now, cooldown):
            logger.info(
                "alert_deduplicated field_id=%s type=%s cooldown_days=%s",
                field_id, alert_type, cooldown,
            )
            return None

        alert = await self.repo.create(
            field_id=field_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            details=details,
        )
        logger.info("alert_created field_id=%s type=%s severity=%s", field_id, alert_type, severity)
        return alert

    async def alert_stress_detected(
        self,
        field_id: UUID,
        stress_class: str,
        stress_driver: str,
        confidence: Optional[float],
        health_score: Optional[float],
    ):
        severity = "CRITICAL" if stress_class == "SEVERE_STRESS" else "WARNING"
        driver_note = stress_driver.replace("_", " ").title() if stress_driver else "Unknown"
        message = (
            f"{stress_class.replace('_', ' ').title()} detected"
            f"{f' (likely driver: {driver_note})' if stress_driver not in (None, 'NONE', 'UNKNOWN') else ''}."
        )
        return await self.create_alert_if_needed(
            field_id=field_id,
            alert_type=ALERT_TYPE_STRESS_DETECTED,
            severity=severity,
            message=message,
            details={
                "stress_class": stress_class,
                "stress_driver": stress_driver,
                "confidence": confidence,
                "health_score": health_score,
            },
        )

    async def alert_ndvi_consecutive_decline(
        self,
        field_id: UUID,
        consecutive_declines: int,
        ndvi_latest: Optional[float],
    ):
        if consecutive_declines < NDVI_DECLINE_ALERT_THRESHOLD:
            return None
        message = f"NDVI has declined for {consecutive_declines} consecutive observations."
        return await self.create_alert_if_needed(
            field_id=field_id,
            alert_type=ALERT_TYPE_NDVI_CONSECUTIVE_DECLINE,
            severity="WARNING",
            message=message,
            details={"consecutive_declines": consecutive_declines, "ndvi_latest": ndvi_latest},
        )

    async def alert_health_decline(
        self,
        field_id: UUID,
        previous_score: float,
        current_score: float,
    ):
        drop = previous_score - current_score
        if drop < HEALTH_DECLINE_THRESHOLD:
            return None
        message = f"Health score dropped {drop:.0f} points (from {previous_score:.0f} to {current_score:.0f})."
        return await self.create_alert_if_needed(
            field_id=field_id,
            alert_type=ALERT_TYPE_HEALTH_DECLINE,
            severity="WARNING",
            message=message,
            details={"previous_score": previous_score, "current_score": current_score, "drop": drop},
        )
