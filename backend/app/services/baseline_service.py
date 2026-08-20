"""
Historical baseline computation service.

For each field × crop × season × growth_period, calculates:
  mean, std, p10, p90 of NDVI, NDRE, NDMI, GNDVI, EVI, VH/VV

These statistics are the reference distribution used by the anomaly detector.
The z-score layer (Layer A) is always active — it does NOT require a trained
ML model.

Growth period bucketing:
  early   : days   1–30  after sowing
  mid     : days  31–75
  late    : days  76–120
  mature  : days 121+
  unknown : no sowing date available

The pure functions (_growth_period, _safe_stats) have NO external dependencies
and can be imported directly by unit tests without the DB stack.
"""
from __future__ import annotations

import statistics
from datetime import date
from typing import Dict, List, Optional
from uuid import UUID

# ---- Graceful logging fallback for unit-test contexts ----
try:
    from app.core.logging import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging as _log
    logger = _log.getLogger(__name__)  # type: ignore[assignment]

# Public constants
MIN_OBS_FOR_BASELINE   = 3   # absolute minimum — warns below this
IDEAL_OBS_FOR_BASELINE = 8   # target for high-confidence baselines

_INDEX_COLUMNS = ["ndvi", "ndre", "ndmi", "gndvi", "evi", "vh_vv_ratio"]


# ---------------------------------------------------------------------------
# Pure helpers — no DB / framework dependencies
# ---------------------------------------------------------------------------

def _growth_period(observation_date: date, sowing_date: Optional[date]) -> str:
    """Return the named growth period for an observation relative to sowing date."""
    if sowing_date is None:
        return "unknown"
    days = (observation_date - sowing_date).days
    if days < 0:
        return "pre_sowing"
    if days <= 30:
        return "early"
    if days <= 75:
        return "mid"
    if days <= 120:
        return "late"
    return "mature"


def _safe_stats(values: List) -> Dict[str, Optional[float]]:
    """Compute mean, std, p10, p90 safely. Returns None for each if data is insufficient."""
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return {"mean": None, "std": None, "p10": None, "p90": None}

    if len(clean) == 1:
        return {"mean": clean[0], "std": None, "p10": None, "p90": None}

    sorted_vals = sorted(clean)
    n = len(sorted_vals)
    p10_idx = max(0, int(n * 0.10) - 1)
    p90_idx = min(n - 1, int(n * 0.90))

    return {
        "mean": statistics.mean(clean),
        "std":  statistics.stdev(clean),
        "p10":  sorted_vals[p10_idx],
        "p90":  sorted_vals[p90_idx],
    }


# ---------------------------------------------------------------------------
# BaselineService — DB-backed, all model imports are local to methods
# ---------------------------------------------------------------------------

class BaselineService:
    """
    Computes and retrieves historical index baselines from stored observations.
    All SQLAlchemy and app-model imports are inside methods so this module
    can be imported in unit-test contexts without a live database.
    """

    def __init__(self, db) -> None:  # AsyncSession
        self.db = db

    async def compute_baseline_for_field(self, field_id: UUID) -> list:
        """
        (Re)compute historical baselines for a field from its stored observations.
        Groups by growth period, computes statistics, upserts HistoricalBaseline rows.
        Returns the list of upserted rows.
        """
        from sqlalchemy import select, and_
        from app.models.satellite import HistoricalBaseline, SatelliteObservation
        from app.models.field import Field

        field_result = await self.db.execute(select(Field).where(Field.id == field_id))
        field = field_result.scalar_one_or_none()
        if not field:
            logger.warning("baseline_skip_missing_field field_id=%s", field_id)
            return []

        crop        = field.crop   or "UNKNOWN"
        season      = field.season.value if field.season else "UNKNOWN"
        sowing_date = field.sowing_date

        obs_result = await self.db.execute(
            select(SatelliteObservation)
            .where(SatelliteObservation.field_id == field_id)
            .order_by(SatelliteObservation.observation_date)
        )
        observations = obs_result.scalars().all()

        if not observations:
            logger.info("baseline_no_observations field_id=%s", field_id)
            return []

        # Group by growth period
        period_groups: dict = {}
        for obs in observations:
            period = _growth_period(obs.observation_date, sowing_date)
            period_groups.setdefault(period, []).append(obs)

        baselines = []
        for period, obs_list in period_groups.items():
            if not obs_list:
                continue

            if len(obs_list) < MIN_OBS_FOR_BASELINE:
                logger.info(
                    "baseline_low_obs field_id=%s period=%s count=%s min=%s",
                    field_id, period, len(obs_list), MIN_OBS_FOR_BASELINE,
                )

            # Collect index values
            idx_vals: dict = {k: [] for k in _INDEX_COLUMNS}
            for obs in obs_list:
                for idx in _INDEX_COLUMNS:
                    val = getattr(obs, idx, None)
                    if val is not None:
                        idx_vals[idx].append(val)

            baseline = await self._upsert_baseline(
                field_id=field_id,
                crop=crop,
                season=season,
                growth_period=period,
                observation_count=len(obs_list),
                ndvi_stats=_safe_stats(idx_vals["ndvi"]),
                ndre_stats=_safe_stats(idx_vals["ndre"]),
                ndmi_stats=_safe_stats(idx_vals["ndmi"]),
                gndvi_stats=_safe_stats(idx_vals["gndvi"]),
                evi_stats=_safe_stats(idx_vals["evi"]),
                vhvv_stats=_safe_stats(idx_vals["vh_vv_ratio"]),
                is_demo=field.is_demo,
            )
            baselines.append(baseline)

        await self.db.flush()
        logger.info(
            "baseline_computed field_id=%s periods=%s count=%s",
            field_id, list(period_groups.keys()), len(baselines),
        )
        return baselines

    async def _upsert_baseline(
        self,
        field_id: UUID,
        crop: str,
        season: str,
        growth_period: str,
        observation_count: int,
        ndvi_stats: dict,
        ndre_stats: dict,
        ndmi_stats: dict,
        gndvi_stats: dict,
        evi_stats: dict,
        vhvv_stats: dict,
        is_demo: bool,
    ):
        from sqlalchemy import select, and_
        from app.models.satellite import HistoricalBaseline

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
        existing = result.scalar_one_or_none()

        values = dict(
            observation_count=observation_count,
            mean_ndvi=ndvi_stats["mean"],  std_ndvi=ndvi_stats["std"],
            p10_ndvi=ndvi_stats["p10"],    p90_ndvi=ndvi_stats["p90"],
            mean_ndre=ndre_stats["mean"],  std_ndre=ndre_stats["std"],
            mean_ndmi=ndmi_stats["mean"],  std_ndmi=ndmi_stats["std"],
            mean_gndvi=gndvi_stats["mean"], std_gndvi=gndvi_stats["std"],
            mean_evi=evi_stats["mean"],    std_evi=evi_stats["std"],
            mean_vh_vv=vhvv_stats["mean"], std_vh_vv=vhvv_stats["std"],
            baseline_source="computed",
            is_demo=is_demo,
        )

        if existing:
            for k, v in values.items():
                setattr(existing, k, v)
            return existing

        baseline = HistoricalBaseline(
            field_id=field_id, crop=crop, season=season,
            growth_period=growth_period, **values,
        )
        self.db.add(baseline)
        return baseline

    async def get_baseline_for_observation(
        self,
        field_id: UUID,
        observation_date: date,
        sowing_date: Optional[date] = None,
        crop: str = "UNKNOWN",
        season: str = "UNKNOWN",
    ):
        """Retrieve the best-matching baseline for an observation date."""
        from sqlalchemy import select, and_
        from app.models.satellite import HistoricalBaseline

        period = _growth_period(observation_date, sowing_date)

        result = await self.db.execute(
            select(HistoricalBaseline).where(
                and_(
                    HistoricalBaseline.field_id == field_id,
                    HistoricalBaseline.crop == crop,
                    HistoricalBaseline.season == season,
                    HistoricalBaseline.growth_period == period,
                )
            )
        )
        baseline = result.scalar_one_or_none()

        if baseline is None:
            # Fallback: any period for this field+crop+season
            result = await self.db.execute(
                select(HistoricalBaseline)
                .where(
                    and_(
                        HistoricalBaseline.field_id == field_id,
                        HistoricalBaseline.crop == crop,
                        HistoricalBaseline.season == season,
                    )
                )
                .order_by(HistoricalBaseline.observation_count.desc())
                .limit(1)
            )
            baseline = result.scalar_one_or_none()

        return baseline

    def get_confidence_note(self, baseline) -> str:
        """Human-readable note about baseline reliability."""
        if baseline is None:
            return (
                "No historical baseline available. "
                f"Run analysis on at least {MIN_OBS_FOR_BASELINE} "
                "observations to build a baseline."
            )
        if baseline.observation_count < MIN_OBS_FOR_BASELINE:
            return (
                f"Baseline built from only {baseline.observation_count} "
                "observations — confidence is low."
            )
        if baseline.observation_count < IDEAL_OBS_FOR_BASELINE:
            return (
                f"Baseline built from {baseline.observation_count} observations. "
                f"Confidence improves towards {IDEAL_OBS_FOR_BASELINE} observations."
            )
        return (
            f"Baseline built from {baseline.observation_count} "
            "observations — confidence is good."
        )
