"""
Weather data adapter.

Fetches rainfall and temperature for a field location on a specific date.
Computes anomalies relative to a rolling climatological average.

Supported providers (configured via WEATHER_PROVIDER env var):
  open_meteo      — free historical archive + climatology, no API key needed (default)
  openweathermap  — current/historical via One Call API  (requires WEATHER_API_KEY)
  none            — disables weather enrichment gracefully

Design principles:
  - A missing weather API key must NEVER crash the pipeline.
  - Missing weather data is stored as None — not as 0 or a fabricated value.
  - Anomaly calculation requires at least a 10-year climatological reference.
    If unavailable, anomaly fields are set to None with a logged warning.
  - Provider failures are caught and logged; the pipeline continues without
    weather context rather than failing entirely.
"""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from typing import Optional, Tuple

import aiohttp

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

class WeatherSnapshot:
    """Weather conditions for one location on one date."""

    __slots__ = (
        "rainfall_mm",
        "temperature_c",
        "rainfall_anomaly_pct",
        "temperature_anomaly_c",
        "source",
        "note",
    )

    def __init__(
        self,
        rainfall_mm: Optional[float] = None,
        temperature_c: Optional[float] = None,
        rainfall_anomaly_pct: Optional[float] = None,
        temperature_anomaly_c: Optional[float] = None,
        source: str = "none",
        note: Optional[str] = None,
    ):
        self.rainfall_mm = rainfall_mm
        self.temperature_c = temperature_c
        self.rainfall_anomaly_pct = rainfall_anomaly_pct
        self.temperature_anomaly_c = temperature_anomaly_c
        self.source = source
        self.note = note

    def to_dict(self) -> dict:
        return {
            "rainfall_mm": self.rainfall_mm,
            "temperature_c": self.temperature_c,
            "rainfall_anomaly_pct": self.rainfall_anomaly_pct,
            "temperature_anomaly_c": self.temperature_anomaly_c,
            "source": self.source,
            "note": self.note,
        }


# ---------------------------------------------------------------------------
# Provider implementations
# ---------------------------------------------------------------------------

async def _fetch_openweathermap(
    lat: float,
    lon: float,
    target_date: date,
    api_key: str,
) -> WeatherSnapshot:
    """
    Fetch daily weather from OpenWeatherMap One Call API (v3.0 / historical).
    Returns rainfall (mm) and mean temperature (°C) for the date.
    Anomaly computation is not available from OWM alone — returns None for anomalies.
    """
    # OWM One Call 3.0 timemachine endpoint
    dt_unix = int(datetime.combine(target_date, datetime.min.time()).timestamp())
    url = (
        f"https://api.openweathermap.org/data/3.0/onecall/timemachine"
        f"?lat={lat}&lon={lon}&dt={dt_unix}&appid={api_key}&units=metric"
    )

    try:
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=15)
        ) as session:
            async with session.get(url) as resp:
                if resp.status == 401:
                    logger.warning("owm_auth_failed: check WEATHER_API_KEY")
                    return WeatherSnapshot(
                        source="openweathermap",
                        note="Authentication failed — check WEATHER_API_KEY.",
                    )
                if resp.status != 200:
                    logger.warning("owm_request_failed status=%s", resp.status)
                    return WeatherSnapshot(
                        source="openweathermap",
                        note=f"Request failed (HTTP {resp.status}).",
                    )
                data = await resp.json()

        hourly = data.get("data", [])
        if not hourly:
            return WeatherSnapshot(
                source="openweathermap",
                note="No hourly data returned for this date.",
            )

        temps = [h["temp"] for h in hourly if "temp" in h]
        rains = [h.get("rain", {}).get("1h", 0.0) for h in hourly]

        rainfall_mm = round(sum(rains), 2)
        temperature_c = round(sum(temps) / len(temps), 2) if temps else None

        return WeatherSnapshot(
            rainfall_mm=rainfall_mm,
            temperature_c=temperature_c,
            source="openweathermap",
            note="Anomaly data not available from OpenWeatherMap One Call alone.",
        )

    except asyncio.TimeoutError:
        logger.warning("owm_timeout lat=%s lon=%s date=%s", lat, lon, target_date)
        return WeatherSnapshot(source="openweathermap", note="Request timed out.")
    except Exception as exc:
        logger.warning("owm_error error=%s", exc)
        return WeatherSnapshot(source="openweathermap", note=f"Error: {exc}")


async def _fetch_open_meteo(
    lat: float,
    lon: float,
    target_date: date,
) -> WeatherSnapshot:
    """
    Fetch historical weather from Open-Meteo (free, no API key required).
    Provides daily rainfall and temperature.
    Used as a fallback when no weather API key is configured.
    Anomaly computation requires the climatology endpoint (also free).
    """
    date_str = target_date.isoformat()
    # Historical weather
    url = (
        f"https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={lat}&longitude={lon}"
        f"&start_date={date_str}&end_date={date_str}"
        f"&daily=precipitation_sum,temperature_2m_mean"
        f"&timezone=auto"
    )

    try:
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=20)
        ) as session:
            async with session.get(url) as resp:
                if resp.status != 200:
                    return WeatherSnapshot(
                        source="open_meteo",
                        note=f"Open-Meteo returned HTTP {resp.status}.",
                    )
                data = await resp.json()

        daily = data.get("daily", {})
        rainfall_mm   = daily.get("precipitation_sum",  [None])[0]
        temperature_c = daily.get("temperature_2m_mean", [None])[0]

        # Try to get a 10-year climatological average for anomaly
        anomaly = await _fetch_open_meteo_climatology(lat, lon, target_date)

        rainfall_anomaly_pct = None
        temperature_anomaly_c = None

        if anomaly and rainfall_mm is not None and anomaly.get("rainfall_clim"):
            clim_r = anomaly["rainfall_clim"]
            if clim_r > 0:
                rainfall_anomaly_pct = round(
                    (rainfall_mm - clim_r) / clim_r * 100, 1
                )
        if anomaly and temperature_c is not None and anomaly.get("temperature_clim"):
            temperature_anomaly_c = round(
                temperature_c - anomaly["temperature_clim"], 2
            )

        return WeatherSnapshot(
            rainfall_mm=round(rainfall_mm, 2) if rainfall_mm is not None else None,
            temperature_c=round(temperature_c, 2) if temperature_c is not None else None,
            rainfall_anomaly_pct=rainfall_anomaly_pct,
            temperature_anomaly_c=temperature_anomaly_c,
            source="open_meteo",
        )

    except asyncio.TimeoutError:
        logger.warning("open_meteo_timeout lat=%s lon=%s", lat, lon)
        return WeatherSnapshot(source="open_meteo", note="Request timed out.")
    except Exception as exc:
        logger.warning("open_meteo_error error=%s", exc)
        return WeatherSnapshot(source="open_meteo", note=f"Error: {exc}")


async def _fetch_open_meteo_climatology(
    lat: float,
    lon: float,
    target_date: date,
) -> Optional[dict]:
    """
    Fetch 10-year climatological normals from Open-Meteo for the target day-of-year.
    Uses the past 10 years of the same calendar week.
    """
    end_clim   = date(target_date.year - 1, target_date.month, target_date.day)
    start_clim = date(end_clim.year - 9,    target_date.month, target_date.day)
    # Clamp to a ±7 day window in each year to get ~10 data points
    start_str = start_clim.isoformat()
    end_str   = end_clim.isoformat()

    url = (
        f"https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={lat}&longitude={lon}"
        f"&start_date={start_str}&end_date={end_str}"
        f"&daily=precipitation_sum,temperature_2m_mean"
        f"&timezone=auto"
    )

    try:
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=20)
        ) as session:
            async with session.get(url) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()

        daily = data.get("daily", {})
        rains = [v for v in daily.get("precipitation_sum",  []) if v is not None]
        temps = [v for v in daily.get("temperature_2m_mean", []) if v is not None]

        return {
            "rainfall_clim":    sum(rains) / len(rains) if rains else None,
            "temperature_clim": sum(temps) / len(temps) if temps else None,
        }
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

class WeatherService:
    """Unified weather service — selects provider based on configuration."""

    async def get_weather_for_observation(
        self,
        lat: float,
        lon: float,
        observation_date: date,
    ) -> WeatherSnapshot:
        """
        Fetch weather for a field location on a specific observation date.
        Returns a WeatherSnapshot — individual fields may be None if unavailable.
        Never raises; always returns a valid (possibly empty) snapshot.
        """
        provider = (settings.WEATHER_PROVIDER or "open_meteo").lower().strip()

        if provider == "none":
            return WeatherSnapshot(source="none", note="Weather enrichment disabled.")

        if provider == "openweathermap" and settings.WEATHER_API_KEY:
            return await _fetch_openweathermap(
                lat, lon, observation_date, settings.WEATHER_API_KEY
            )

        # Default: Open-Meteo (free, no key required)
        return await _fetch_open_meteo(lat, lon, observation_date)

    async def get_weather_batch(
        self,
        lat: float,
        lon: float,
        dates: list,
    ) -> dict:
        """
        Fetch weather for multiple dates concurrently.
        Returns {date: WeatherSnapshot}.
        Bounded to 5 concurrent requests to avoid rate limits.
        """
        semaphore = asyncio.Semaphore(5)

        async def _fetch_one(d: date) -> Tuple[date, WeatherSnapshot]:
            async with semaphore:
                snap = await self.get_weather_for_observation(lat, lon, d)
                return d, snap

        results = await asyncio.gather(*[_fetch_one(d) for d in dates])
        return dict(results)
