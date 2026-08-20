"""
Vegetation and remote-sensing index calculations.

All formulas use standard published definitions.
Input bands are surface reflectance values scaled 0–1 (or 0–10000 for GEE raw).
Returns float in range [-1, 1] for ratio indices.

References:
- NDVI: Rouse et al. (1974)
- EVI: Huete et al. (2002)
- SAVI: Huete (1988)
- NDRE: Gitelson & Merzlyak (1994)
- GNDVI: Gitelson et al. (1996)
- NDWI: Gao (1996)
- NDMI: Hunt & Rock (1989)
"""
from __future__ import annotations

from typing import Optional
import numpy as np


def safe_ratio(numerator: float, denominator: float, fallback: float = np.nan) -> float:
    """Compute a ratio index, returning fallback if denominator is near zero."""
    if abs(denominator) < 1e-10:
        return fallback
    return float(numerator / denominator)


def ndvi(nir: float, red: float) -> float:
    """
    NDVI — Normalized Difference Vegetation Index.
    Range: [-1, 1]. Healthy vegetation: ~0.4–0.9.
    """
    return safe_ratio(nir - red, nir + red)


def gndvi(nir: float, green: float) -> float:
    """
    GNDVI — Green NDVI. More sensitive to chlorophyll than NDVI.
    Range: [-1, 1].
    """
    return safe_ratio(nir - green, nir + green)


def evi(nir: float, red: float, blue: float, L: float = 1.0, C1: float = 6.0, C2: float = 7.5, G: float = 2.5) -> float:
    """
    EVI — Enhanced Vegetation Index.
    Less saturated in dense vegetation. Requires blue band.
    Range: approximately [-1, 1], typical vegetation: 0.2–0.8.
    """
    denom = nir + C1 * red - C2 * blue + L
    if abs(denom) < 1e-10:
        return np.nan
    return float(G * (nir - red) / denom)


def savi(nir: float, red: float, L: float = 0.5) -> float:
    """
    SAVI — Soil-Adjusted Vegetation Index.
    L=0.5 is a commonly used default for intermediate vegetation density.
    Range: approximately [-1, 1].
    """
    denom = nir + red + L
    if abs(denom) < 1e-10:
        return np.nan
    return float(((nir - red) / denom) * (1 + L))


def ndre(nir: float, red_edge: float) -> float:
    """
    NDRE — Normalized Difference Red Edge Index.
    Sensitive to chlorophyll in moderate-to-dense canopies.
    Useful for nutrient stress detection.
    Range: [-1, 1].
    """
    return safe_ratio(nir - red_edge, nir + red_edge)


def ndwi(green: float, nir: float) -> float:
    """
    NDWI — Normalized Difference Water Index (Gao 1996 open-water version).
    Range: [-1, 1]. Positive values indicate open water.
    """
    return safe_ratio(green - nir, green + nir)


def ndmi(nir: float, swir: float) -> float:
    """
    NDMI — Normalized Difference Moisture Index.
    Uses SWIR band. Negative values suggest moisture deficit.
    Range: [-1, 1].
    """
    return safe_ratio(nir - swir, nir + swir)


def vh_vv_ratio(vh: float, vv: float) -> float:
    """
    SAR VH/VV ratio (in linear power).
    Sensitive to canopy structure and moisture.
    Input should be in dB — converts to linear before ratio.
    """
    vv_lin = 10 ** (vv / 10)
    vh_lin = 10 ** (vh / 10)
    if abs(vv_lin) < 1e-15:
        return np.nan
    ratio_db = float(10 * np.log10(vh_lin / vv_lin))
    return ratio_db


def compute_all_indices(
    nir: Optional[float],
    red: Optional[float],
    green: Optional[float],
    blue: Optional[float],
    red_edge: Optional[float],
    swir: Optional[float],
    vv_db: Optional[float],
    vh_db: Optional[float],
) -> dict:
    """
    Compute all available indices from the provided bands.
    Missing bands result in NaN for dependent indices.
    Returns a dict with all indices.
    """
    result: dict = {}

    if nir is not None and red is not None:
        result["ndvi"] = ndvi(nir, red)
        result["savi"] = savi(nir, red)

    if nir is not None and green is not None:
        result["gndvi"] = gndvi(nir, green)
        result["ndwi"] = ndwi(green, nir)

    if nir is not None and red is not None and blue is not None:
        result["evi"] = evi(nir, red, blue)

    if nir is not None and red_edge is not None:
        result["ndre"] = ndre(nir, red_edge)

    if nir is not None and swir is not None:
        result["ndmi"] = ndmi(nir, swir)

    if vv_db is not None and vh_db is not None:
        result["vv"] = vv_db
        result["vh"] = vh_db
        result["vh_vv_ratio"] = vh_vv_ratio(vh_db, vv_db)

    # Replace nan with None for JSON serialization
    return {k: (None if (v is not None and np.isnan(v)) else v) for k, v in result.items()}
