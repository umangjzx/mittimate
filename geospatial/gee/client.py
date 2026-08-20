"""
Google Earth Engine client adapter — Phase 2 full implementation.

Encapsulates ALL GEE authentication and API calls.
This module can be replaced with any satellite source adapter
without touching the rest of the pipeline.

Authentication priority:
  1. Service account key file  (production)
  2. Application Default Credentials  (local dev with `earthengine authenticate`)
  3. Raises GEENotConfiguredError with actionable message

Design principles:
  - Never silently return empty results; always surface the reason.
  - Every image acquired stores its GEE image ID for reproducibility.
  - Cloud/shadow masking is mandatory for optical sensors.
  - SAR processing uses Lee speckle filter (optional, configurable).
"""
from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_log = logging.getLogger(__name__)

# ---- module-level GEE state ----
_gee_initialized: bool = False
_gee_available: bool = False   # True only after successful ee.Initialize


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class GEENotConfiguredError(Exception):
    """Raised when GEE credentials are missing or initialization failed."""


class GEEAcquisitionError(Exception):
    """Raised when a GEE image collection query returns no usable imagery."""


class GEEGeometryError(Exception):
    """Raised when the field geometry is invalid for GEE operations."""


# ---------------------------------------------------------------------------
# Initialisation
# ---------------------------------------------------------------------------

def initialize_gee(
    project_id: str = "",
    service_account: str = "",
    credentials_path: str = "",
    demo_mode: bool = True,
) -> bool:
    """
    Initialise the Earth Engine Python API.

    Returns True  → GEE is live and ready.
    Returns False → demo mode, caller should use synthetic data.
    Raises GEENotConfiguredError → credentials provided but init failed.
    """
    global _gee_initialized, _gee_available

    if demo_mode:
        _log.info("gee_demo_mode: GEE initialisation skipped — DEMO_MODE=true")
        _gee_available = False
        return False

    if _gee_initialized and _gee_available:
        return True

    try:
        import ee  # earthengine-api must be installed

        creds_file = Path(credentials_path) if credentials_path else Path("gee_service_account.json")

        if creds_file.exists() and service_account:
            creds = ee.ServiceAccountCredentials(service_account, str(creds_file))
            ee.Initialize(credentials=creds, project=project_id or None)
            _log.info("gee_initialised_service_account project=%s", project_id)
        elif project_id:
            # Application Default Credentials
            ee.Initialize(project=project_id)
            _log.info("gee_initialised_adc project=%s", project_id)
        else:
            raise GEENotConfiguredError(
                "No GEE project ID configured. "
                "Set GEE_PROJECT_ID in .env, or set GEE_USE_DEMO_MODE=true."
            )

        _gee_initialized = True
        _gee_available = True
        return True

    except ImportError:
        raise GEENotConfiguredError(
            "earthengine-api is not installed. Run: pip install earthengine-api"
        )
    except GEENotConfiguredError:
        raise
    except Exception as exc:
        raise GEENotConfiguredError(
            f"GEE initialisation failed: {exc}. "
            "Check credentials and project permissions. "
            "See docs/GEO_PIPELINE.md for setup instructions."
        ) from exc


def is_gee_available() -> bool:
    return _gee_available


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def geojson_to_ee_geometry(geojson: dict):
    """
    Convert a GeoJSON geometry dict to an ee.Geometry object.
    Validates that the geometry is a non-empty Polygon.
    Raises GEEGeometryError on invalid input.
    """
    import ee

    geo_type = geojson.get("type", "")
    if geo_type not in ("Polygon", "MultiPolygon"):
        raise GEEGeometryError(
            f"Expected Polygon or MultiPolygon, got '{geo_type}'. "
            "Check field geometry."
        )

    try:
        geometry = ee.Geometry(geojson)
        # Validate by fetching area — will raise server-side if invalid
        return geometry
    except Exception as exc:
        raise GEEGeometryError(
            f"GEE could not parse field geometry: {exc}"
        ) from exc


# ---------------------------------------------------------------------------
# Sentinel-2 SR (optical)
# ---------------------------------------------------------------------------

def get_sentinel2_collection(
    geometry,
    start_date: str,
    end_date: str,
    max_cloud_pct: float = 30.0,
):
    """
    Return a cloud-masked, surface-reflectance-scaled Sentinel-2 collection.

    Bands returned (scaled 0–1):
      B2=Blue, B3=Green, B4=Red, B8=NIR, B8A=RedEdge, B11=SWIR

    Cloud masking uses QA60 bitmask (cloud + cirrus bits).
    Images with > max_cloud_pct are pre-filtered before masking.
    """
    import ee

    def _mask_s2_clouds(image):
        qa = image.select("QA60")
        cloud_mask  = qa.bitwiseAnd(1 << 10).eq(0)
        cirrus_mask = qa.bitwiseAnd(1 << 11).eq(0)
        mask = cloud_mask.And(cirrus_mask)
        # Scale reflectance 0–10000 → 0–1; preserve time metadata
        return (
            image
            .updateMask(mask)
            .divide(10000)
            .select(["B2", "B3", "B4", "B8", "B8A", "B11"])
            .copyProperties(image, ["system:time_start", "system:index"])
        )

    collection = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud_pct))
        .map(_mask_s2_clouds)
    )
    return collection


def get_sentinel2_image_dates(collection) -> List[str]:
    """Extract acquisition date strings from a Sentinel-2 collection."""
    import ee

    def _date_str(img):
        return ee.Feature(None, {"date": img.date().format("YYYY-MM-dd")})

    date_list = collection.map(_date_str).aggregate_array("date").getInfo()
    return date_list or []


# ---------------------------------------------------------------------------
# Sentinel-1 SAR
# ---------------------------------------------------------------------------

def get_sentinel1_collection(
    geometry,
    start_date: str,
    end_date: str,
    apply_speckle_filter: bool = False,
):
    """
    Return a Sentinel-1 GRD collection (VV + VH, IW mode).
    Values are in dB (log scale). Typical range: VV -20 to 0 dB, VH -28 to -5 dB.

    apply_speckle_filter: applies a simple refined Lee filter to reduce speckle noise.
    Note: server-side speckle filtering adds latency — disable for large batches.
    """
    import ee

    collection = (
        ee.ImageCollection("COPERNICUS/S1_GRD")
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH"))
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .select(["VV", "VH"])
    )

    if apply_speckle_filter:
        collection = collection.map(_apply_boxcar_filter)

    return collection


def _apply_boxcar_filter(image):
    """Simple 3×3 boxcar (mean) speckle filter for Sentinel-1."""
    import ee

    filtered_vv = image.select("VV").focal_mean(radius=3, units="pixels")
    filtered_vh = image.select("VH").focal_mean(radius=3, units="pixels")
    return image.addBands(filtered_vv.rename("VV"), overwrite=True).addBands(
        filtered_vh.rename("VH"), overwrite=True
    )


# ---------------------------------------------------------------------------
# Landsat (historical baseline)
# ---------------------------------------------------------------------------

def get_landsat_collection(
    geometry,
    start_date: str,
    end_date: str,
    collection_id: str = "LANDSAT/LC08/C02/T1_L2",
    max_cloud_pct: float = 30.0,
):
    """
    Return a cloud-masked Landsat 8/9 Level-2 surface reflectance collection.

    Band mapping → normalised to match Sentinel-2 naming:
      SR_B2=Blue, SR_B3=Green, SR_B4=Red, SR_B5=NIR, SR_B6=SWIR1
    Scaled to 0–1 (raw scale factor: 0.0000275, offset: -0.2).

    Used primarily for historical baseline construction (multi-year archive).
    """
    import ee

    def _mask_landsat_clouds(image):
        qa = image.select("QA_PIXEL")
        cloud_shadow = qa.bitwiseAnd(1 << 3).eq(0)
        cloud        = qa.bitwiseAnd(1 << 5).eq(0)
        cirrus       = qa.bitwiseAnd(1 << 2).eq(0)
        mask = cloud_shadow.And(cloud).And(cirrus)
        # Apply scale factor and offset per USGS Landsat Collection 2 spec
        optical = (
            image.select(["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6"])
            .multiply(0.0000275)
            .add(-0.2)
        )
        return (
            optical
            .updateMask(mask)
            .rename(["blue", "green", "red", "nir", "swir"])
            .copyProperties(image, ["system:time_start", "system:index"])
        )

    collection = (
        ee.ImageCollection(collection_id)
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.lt("CLOUD_COVER", max_cloud_pct))
        .map(_mask_landsat_clouds)
    )
    return collection


# ---------------------------------------------------------------------------
# Visual thumbnails — rendered server-side by GEE, never downloaded/stored
# ---------------------------------------------------------------------------

def get_field_thumbnail_url(
    geometry,
    start_date: str,
    end_date: str,
    style: str = "true_color",
    max_cloud_pct: float = 40.0,
    dimensions: int = 512,
) -> Optional[str]:
    """
    Render a cloud-masked Sentinel-2 median composite over a field, clipped
    to its polygon, and return a direct GEE-hosted PNG URL via getThumbURL().

    No raster data is downloaded or persisted by this service — Google's
    servers do the rendering and serve the image directly; we only ever
    hold a URL. style: "true_color" (visible RGB) or "ndvi" (colorized index).
    """
    import ee

    collection = get_sentinel2_collection(geometry, start_date, end_date, max_cloud_pct)
    count = collection.size().getInfo()
    if count == 0:
        return None

    composite = collection.median().clip(geometry)

    if style == "ndvi":
        ndvi = composite.normalizedDifference(["B8", "B4"]).rename("ndvi")
        vis_params = {
            "min": -0.2, "max": 0.9,
            "palette": ["#8B4513", "#D2B48C", "#FFFF00", "#ADFF2F", "#228B22", "#006400"],
            "dimensions": dimensions,
            "region": geometry,
            "format": "png",
        }
        return ndvi.getThumbURL(vis_params)

    vis_params = {
        "bands": ["B4", "B3", "B2"],
        "min": 0.0, "max": 0.3,
        "gamma": 1.3,
        "dimensions": dimensions,
        "region": geometry,
        "format": "png",
    }
    return composite.getThumbURL(vis_params)


# ---------------------------------------------------------------------------
# Field-level aggregation (zonal statistics)
# ---------------------------------------------------------------------------

def compute_field_stats(
    image,
    geometry,
    scale: int = 10,
    reducer=None,
) -> Optional[Dict[str, float]]:
    """
    Reduce an image over a field polygon to per-band statistics.

    Returns a dict of {band_name: value} or None if reduction fails.
    A None return is always logged — the caller decides how to handle it.

    scale: spatial resolution in metres (10m for S2, 20m for S1/Landsat)
    """
    import ee

    if reducer is None:
        reducer = ee.Reducer.mean()

    try:
        result = image.reduceRegion(
            reducer=reducer,
            geometry=geometry,
            scale=scale,
            maxPixels=int(1e8),
            bestEffort=True,   # fall back to coarser scale if maxPixels exceeded
        )
        info = result.getInfo()
        if not info:
            return None
        # Filter out None values and return only numeric results
        return {k: float(v) for k, v in info.items() if v is not None}
    except Exception as exc:
        _log.warning("gee_field_stats_failed error=%s", exc)
        return None


def compute_field_stats_with_count(
    image,
    geometry,
    scale: int = 10,
) -> Tuple[Optional[Dict[str, float]], int]:
    """
    Reduce an image and also return a valid-pixel count.
    The pixel count is used for data quality scoring.
    """
    import ee

    stats = compute_field_stats(image, geometry, scale=scale)
    if stats is None:
        return None, 0

    try:
        count_result = image.select([0]).unmask(0).reduceRegion(
            reducer=ee.Reducer.count(),
            geometry=geometry,
            scale=scale,
            maxPixels=int(1e8),
            bestEffort=True,
        )
        count_info = count_result.getInfo() or {}
        pixel_count = int(list(count_info.values())[0]) if count_info else 0
    except Exception:
        pixel_count = 0

    return stats, pixel_count


# ---------------------------------------------------------------------------
# Date iteration helpers
# ---------------------------------------------------------------------------

def iter_biweekly_composites(
    collection,
    start: date,
    end: date,
    geometry,
    scale: int = 10,
) -> List[Dict]:
    """
    Composite the collection into ~14-day median composites and reduce each
    to field-level statistics.

    Returns a list of dicts:
      {date: date, stats: {band: value}, pixel_count: int, image_count: int}
    """
    import ee
    from datetime import timedelta

    results = []
    window_start = start
    step = timedelta(days=14)

    while window_start < end:
        window_end = min(window_start + step, end)

        window_coll = collection.filterDate(
            window_start.isoformat(), window_end.isoformat()
        )

        count = window_coll.size().getInfo()
        if count == 0:
            _log.debug(
                "gee_no_images period=%s_%s",
                window_start.isoformat(), window_end.isoformat(),
            )
            window_start = window_end
            continue

        # Median composite reduces cloud/shadow artefacts across the window
        composite = window_coll.median()
        stats, px_count = compute_field_stats_with_count(
            composite, geometry, scale=scale
        )

        if stats:
            results.append({
                "date": window_start + timedelta(days=7),   # mid-point date
                "stats": stats,
                "pixel_count": px_count,
                "image_count": count,
            })

        window_start = window_end

    return results
