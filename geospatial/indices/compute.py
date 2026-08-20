"""
Index computation pipeline.

Translates raw GEE band statistics (from field-level reduction) into
the full set of vegetation and moisture indices stored in SatelliteObservation.

Design:
  - Input:  dict of {band_name: float} from GEE reduceRegion
  - Output: dict of {index_name: float | None}
  - Every index that cannot be computed (missing bands) returns None explicitly.
  - NaN values are never stored — they are converted to None.
  - Computation is pure Python + NumPy; no GEE dependency here.

Band name mapping (GEE → internal):
  Sentinel-2:  B2=blue, B3=green, B4=red, B8=nir, B8A=red_edge, B11=swir
  Landsat 8/9: blue, green, red, nir, swir  (already renamed in client.py)
  Sentinel-1:  VV, VH  (upper-case from GEE)
"""
from __future__ import annotations

import math
from typing import Dict, Optional

from ml.features.vegetation_indices import (
    ndvi, gndvi, evi, savi, ndre, ndwi, ndmi, vh_vv_ratio,
)


# ---------------------------------------------------------------------------
# Band name normalisation
# ---------------------------------------------------------------------------

# Map raw GEE band names → canonical internal names
_SENTINEL2_BAND_MAP: Dict[str, str] = {
    "B2": "blue",
    "B3": "green",
    "B4": "red",
    "B8": "nir",
    "B8A": "red_edge",
    "B11": "swir",
}

_SENTINEL1_BAND_MAP: Dict[str, str] = {
    "VV": "vv",
    "VH": "vh",
}

_LANDSAT_BAND_MAP: Dict[str, str] = {
    # Already normalised in client.py; pass through
    "blue": "blue",
    "green": "green",
    "red": "red",
    "nir": "nir",
    "swir": "swir",
}


def _normalise_bands(raw: Dict[str, Optional[float]], source: str) -> Dict[str, Optional[float]]:
    """Map raw GEE band names to canonical internal names."""
    source_upper = source.upper()
    if "SENTINEL2" in source_upper or "S2" in source_upper:
        band_map = _SENTINEL2_BAND_MAP
    elif "SENTINEL1" in source_upper or "S1" in source_upper:
        band_map = _SENTINEL1_BAND_MAP
    elif "LANDSAT" in source_upper:
        band_map = _LANDSAT_BAND_MAP
    else:
        # Unknown source — try all maps
        band_map = {**_SENTINEL2_BAND_MAP, **_SENTINEL1_BAND_MAP, **_LANDSAT_BAND_MAP}

    normalised: Dict[str, Optional[float]] = {}
    for raw_key, value in raw.items():
        canonical = band_map.get(raw_key, raw_key.lower())
        normalised[canonical] = value
    return normalised


def _safe(v: Optional[float]) -> Optional[float]:
    """Return None if value is None or NaN; else return rounded float."""
    if v is None:
        return None
    try:
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Main computation function
# ---------------------------------------------------------------------------

def compute_indices_from_bands(
    raw_bands: Dict[str, Optional[float]],
    source: str,
) -> Dict[str, Optional[float]]:
    """
    Compute all possible vegetation and moisture indices from raw GEE band values.

    Args:
        raw_bands: dict of {gee_band_name: float | None}
        source:    "SENTINEL2" | "SENTINEL1" | "LANDSAT8" | "LANDSAT9"

    Returns:
        dict with keys matching SatelliteObservation columns:
        ndvi, gndvi, evi, savi, ndre, ndwi, ndmi, vv, vh, vh_vv_ratio
    """
    bands = _normalise_bands(raw_bands, source)

    blue      = _safe(bands.get("blue"))
    green     = _safe(bands.get("green"))
    red       = _safe(bands.get("red"))
    nir       = _safe(bands.get("nir"))
    red_edge  = _safe(bands.get("red_edge"))
    swir      = _safe(bands.get("swir"))
    vv_db     = _safe(bands.get("vv"))
    vh_db     = _safe(bands.get("vh"))

    result: Dict[str, Optional[float]] = {}

    # ---- Optical indices ----
    if nir is not None and red is not None:
        result["ndvi"] = _safe(ndvi(nir, red))
        result["savi"] = _safe(savi(nir, red))

    if nir is not None and green is not None:
        result["gndvi"] = _safe(gndvi(nir, green))
        result["ndwi"]  = _safe(ndwi(green, nir))

    if nir is not None and red is not None and blue is not None:
        result["evi"] = _safe(evi(nir, red, blue))

    if nir is not None and red_edge is not None:
        result["ndre"] = _safe(ndre(nir, red_edge))

    if nir is not None and swir is not None:
        result["ndmi"] = _safe(ndmi(nir, swir))

    # ---- SAR indices ----
    if vv_db is not None:
        result["vv"] = round(vv_db, 4)
    if vh_db is not None:
        result["vh"] = round(vh_db, 4)
    if vv_db is not None and vh_db is not None:
        result["vh_vv_ratio"] = _safe(vh_vv_ratio(vh_db, vv_db))

    # Round all optical indices to 4 decimal places
    for key in ("ndvi", "gndvi", "evi", "savi", "ndre", "ndwi", "ndmi"):
        if result.get(key) is not None:
            result[key] = round(result[key], 4)

    return result


# ---------------------------------------------------------------------------
# Data quality score for one observation
# ---------------------------------------------------------------------------

def score_observation_completeness(indices: Dict[str, Optional[float]]) -> float:
    """
    Score an observation's index completeness: 0.0 (all None) → 1.0 (all present).
    Used to populate SatelliteObservation.data_quality_score.
    """
    optical_keys = ["ndvi", "gndvi", "evi", "savi", "ndre", "ndwi", "ndmi"]
    sar_keys     = ["vv", "vh", "vh_vv_ratio"]

    optical_present = sum(1 for k in optical_keys if indices.get(k) is not None)
    sar_present     = sum(1 for k in sar_keys     if indices.get(k) is not None)

    # Optical counts more — NDVI family is the primary signal
    optical_score = optical_present / len(optical_keys) * 0.75
    sar_score     = sar_present     / len(sar_keys)     * 0.25

    return round(optical_score + sar_score, 3)
