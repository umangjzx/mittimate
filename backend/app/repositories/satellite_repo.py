"""
Satellite observation repository.

Provides:
  - Batch upsert (insert-or-update) for processed observations
  - Time-range queries for feature engineering
  - Latest-per-field lookup for dashboard display
  - Baseline retrieval helpers

All writes use PostgreSQL INSERT … ON CONFLICT DO UPDATE so the pipeline
is idempotent — re-running for the same field + date + source is safe.
"""
from __future__ import annotations

from datetime import date
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy import select, and_, func, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.satellite import HistoricalBaseline, SatelliteObservation


class SatelliteRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # -----------------------------------------------------------------------
    # Observation writes
    # -----------------------------------------------------------------------

    async def upsert_observation(
        self,
        field_id: UUID,
        source: str,
        observation_date: date,
        **index_values,
    ) -> SatelliteObservation:
        """
        Insert or update a satellite observation.
        The unique key is (field_id, source, observation_date).
        """
        # Try to load existing first
        result = await self.db.execute(
            select(SatelliteObservation).where(
                and_(
                    SatelliteObservation.field_id == field_id,
                    SatelliteObservation.source == source,
                    SatelliteObservation.observation_date == observation_date,
                )
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            for k, v in index_values.items():
                if hasattr(existing, k):
                    setattr(existing, k, v)
            await self.db.flush()
            return existing

        obs = SatelliteObservation(
            field_id=field_id,
            source=source,
            observation_date=observation_date,
            **{k: v for k, v in index_values.items() if hasattr(SatelliteObservation, k)},
        )
        self.db.add(obs)
        await self.db.flush()
        await self.db.refresh(obs)
        return obs

    async def bulk_upsert_observations(
        self,
        observations: List[Dict],
    ) -> int:
        """
        Bulk upsert a list of observation dicts.
        Each dict must contain: field_id, source, observation_date.
        Returns count of rows upserted.

        Uses PostgreSQL's INSERT … ON CONFLICT DO UPDATE for efficiency.
        """
        if not observations:
            return 0

        # Callers (e.g. cloud_filter.filter_observations) may attach extra
        # bookkeeping keys that aren't real columns (e.g. quality_flags) —
        # pg_insert(...).values() rejects any key not on the table, so drop
        # anything that isn't an actual SatelliteObservation column.
        valid_columns = {col.name for col in SatelliteObservation.__table__.columns}
        clean_observations = [
            {k: v for k, v in obs.items() if k in valid_columns}
            for obs in observations
        ]

        stmt = pg_insert(SatelliteObservation).values(clean_observations)
        update_cols = {
            col.name: stmt.excluded[col.name]
            for col in SatelliteObservation.__table__.columns
            if col.name not in ("id", "field_id", "source", "observation_date", "created_at")
        }
        stmt = stmt.on_conflict_do_update(
            constraint="uq_obs_field_source_date",
            set_=update_cols,
        )
        result = await self.db.execute(stmt)
        await self.db.flush()
        return result.rowcount or len(observations)

    # -----------------------------------------------------------------------
    # Observation reads
    # -----------------------------------------------------------------------

    async def get_by_field_and_daterange(
        self,
        field_id: UUID,
        start_date: date,
        end_date: date,
        source: Optional[str] = None,
    ) -> List[SatelliteObservation]:
        """Fetch time-ordered observations for a field within a date range."""
        q = select(SatelliteObservation).where(
            and_(
                SatelliteObservation.field_id == field_id,
                SatelliteObservation.observation_date >= start_date,
                SatelliteObservation.observation_date <= end_date,
            )
        )
        if source:
            q = q.where(SatelliteObservation.source == source)
        q = q.order_by(SatelliteObservation.observation_date)
        result = await self.db.execute(q)
        return result.scalars().all()

    async def get_latest_for_field(
        self,
        field_id: UUID,
        source: Optional[str] = None,
    ) -> Optional[SatelliteObservation]:
        """Return the most recent observation for a field."""
        q = select(SatelliteObservation).where(
            SatelliteObservation.field_id == field_id
        )
        if source:
            q = q.where(SatelliteObservation.source == source)
        # Tie-break on created_at: two sources can composite to the same
        # observation_date (e.g. a demo row and a real row both landing on
        # the same biweekly midpoint) — without this, "latest" is ambiguous.
        q = q.order_by(
            SatelliteObservation.observation_date.desc(),
            SatelliteObservation.created_at.desc(),
        ).limit(1)
        result = await self.db.execute(q)
        return result.scalar_one_or_none()

    async def list_for_field(
        self,
        field_id: UUID,
        offset: int = 0,
        limit: int = 20,
        source: Optional[str] = None,
    ) -> List[SatelliteObservation]:
        """Paginated, most-recent-first observation list for a field."""
        q = select(SatelliteObservation).where(
            SatelliteObservation.field_id == field_id
        )
        if source:
            q = q.where(SatelliteObservation.source == source)
        q = q.order_by(SatelliteObservation.observation_date.desc()).offset(offset).limit(limit)
        result = await self.db.execute(q)
        return result.scalars().all()

    async def get_observation_count(
        self,
        field_id: UUID,
        source: Optional[str] = None,
    ) -> int:
        """Count observations for a field (optionally filtered by source)."""
        q = select(func.count(SatelliteObservation.id)).where(
            SatelliteObservation.field_id == field_id
        )
        if source:
            q = q.where(SatelliteObservation.source == source)
        result = await self.db.execute(q)
        return result.scalar_one() or 0

    async def get_latest_per_field(
        self,
        field_ids: Optional[List[UUID]] = None,
    ) -> Dict[UUID, SatelliteObservation]:
        """
        Return the latest observation for each field as a dict.
        Used for dashboard overview queries.

        Ties on observation_date (e.g. two sources compositing to the same
        date) are broken by created_at via a ROW_NUMBER window, so exactly
        one deterministic row comes back per field instead of an arbitrary
        one from a max-date join.
        """
        base = select(SatelliteObservation)
        if field_ids:
            base = base.where(SatelliteObservation.field_id.in_(field_ids))

        row_num = (
            func.row_number()
            .over(
                partition_by=SatelliteObservation.field_id,
                order_by=(
                    SatelliteObservation.observation_date.desc(),
                    SatelliteObservation.created_at.desc(),
                ),
            )
            .label("rn")
        )
        ranked = base.add_columns(row_num).subquery()
        latest = aliased(SatelliteObservation, ranked)

        q = select(latest).where(ranked.c.rn == 1)
        result = await self.db.execute(q)
        rows = result.scalars().all()
        return {row.field_id: row for row in rows}

    # -----------------------------------------------------------------------
    # Baseline reads
    # -----------------------------------------------------------------------

    async def get_baseline(
        self,
        field_id: UUID,
        crop: str,
        season: str,
        growth_period: str,
    ) -> Optional[HistoricalBaseline]:
        result = await self.db.execute(
            select(HistoricalBaseline).where(
                and_(
                    HistoricalBaseline.field_id == field_id,
                    HistoricalBaseline.crop == crop,
                    HistoricalBaseline.season == season,
                    HistoricalBaseline.growth_period == growth_period,
                )
            )
        )
        return result.scalar_one_or_none()

    async def get_baselines_for_field(
        self,
        field_id: UUID,
    ) -> List[HistoricalBaseline]:
        result = await self.db.execute(
            select(HistoricalBaseline)
            .where(HistoricalBaseline.field_id == field_id)
            .order_by(HistoricalBaseline.growth_period)
        )
        return result.scalars().all()

    # -----------------------------------------------------------------------
    # Data staleness check
    # -----------------------------------------------------------------------

    async def days_since_last_observation(self, field_id: UUID) -> Optional[int]:
        """Return how many days since the last satellite observation, or None."""
        latest = await self.get_latest_for_field(field_id)
        if latest is None:
            return None
        return (date.today() - latest.observation_date).days
