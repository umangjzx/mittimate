"""
Cloud and data-quality filtering for satellite observations.

These functions operate on the observation dicts returned by the GEE pipeline
(after field-level reduction) rather than on raw raster data.

This separation allows the same filters to be applied in both real and demo modes.
"""
from __future__ import annotations

from typing import Dict, List, Optional


# ---------------------------------------------------------------------------
# Configurable thresholds (can be overridden from settings)
# ---------------------------------------------------------------------------

DEFAULT_MAX_CLOUD_PCT   = 30.0   # reject individual observations above this
DEFAULT_MIN_VALID_PIXEL = 0.30   # reject if <30% of pixels are valid (non-masked)
DEFAULT_NDVI_MIN        = -0.1   # below this NDVI likely indicates clouds/shadow/water
DEFAULT_NDVI_MAX        = 1.0    # above 1.0 is physically impossible (flag as corrupt)
SAR_VV_RANGE            = (-35.0, 5.0)    # expected dB range for Sentinel-1 VV
SAR_VH_RANGE            = (-45.0, 0.0)    # expected dB range for Sentinel-1 VH


# ---------------------------------------------------------------------------
# Single-observation quality check
# ---------------------------------------------------------------------------

def check_observation_quality(
    obs: Dict,
    max_cloud_pct: float = DEFAULT_MAX_CLOUD_PCT,
    min_valid_pixel_pct: float = DEFAULT_MIN_VALID_PIXEL,
) -> Dict:
    """
    Evaluate data quality for a single reduced satellite observation.

    Returns a quality dict:
    {
        "passes": bool,
        "quality_score": float,   # 0.0–1.0
        "flags": [str],           # list of quality flag descriptions
        "rejection_reason": str | None
    }
    """
    flags: List[str] = []
    deductions: float = 0.0

    # --- Cloud coverage ---
    cloud_pct = obs.get("cloud_percentage", 0.0)
    if cloud_pct is not None:
        if cloud_pct > max_cloud_pct:
            return {
                "passes": False,
                "quality_score": 0.0,
                "flags": [f"Cloud coverage {cloud_pct:.1f}% exceeds threshold {max_cloud_pct:.0f}%"],
                "rejection_reason": (
                    f"Cloud coverage ({cloud_pct:.1f}%) exceeds maximum threshold ({max_cloud_pct:.0f}%). "
                    "Observation rejected."
                ),
            }
        elif cloud_pct > max_cloud_pct * 0.5:
            flags.append(f"Moderate cloud coverage: {cloud_pct:.1f}%")
            deductions += 0.15

    # --- Valid pixel fraction ---
    valid_pct = obs.get("valid_pixel_pct")
    if valid_pct is not None:
        if valid_pct < min_valid_pixel_pct:
            return {
                "passes": False,
                "quality_score": 0.0,
                "flags": [f"Only {valid_pct*100:.0f}% valid pixels — below minimum {min_valid_pixel_pct*100:.0f}%"],
                "rejection_reason": (
                    f"Insufficient valid pixels ({valid_pct*100:.0f}%). "
                    "Observation likely cloud-contaminated or outside the field boundary."
                ),
            }
        elif valid_pct < 0.70:
            flags.append(f"Low valid pixel fraction: {valid_pct*100:.0f}%")
            deductions += 0.10

    # --- NDVI range check ---
    ndvi = obs.get("ndvi")
    if ndvi is not None:
        if ndvi < DEFAULT_NDVI_MIN:
            flags.append(f"NDVI={ndvi:.3f} below physical minimum — possible cloud/shadow contamination")
            deductions += 0.20
        if ndvi > DEFAULT_NDVI_MAX:
            flags.append(f"NDVI={ndvi:.3f} above physical maximum — data corruption suspected")
            deductions += 0.30

    # --- SAR range checks ---
    vv = obs.get("vv")
    if vv is not None and not (SAR_VV_RANGE[0] <= vv <= SAR_VV_RANGE[1]):
        flags.append(f"SAR VV={vv:.1f} dB outside expected range {SAR_VV_RANGE}")
        deductions += 0.10

    vh = obs.get("vh")
    if vh is not None and not (SAR_VH_RANGE[0] <= vh <= SAR_VH_RANGE[1]):
        flags.append(f"SAR VH={vh:.1f} dB outside expected range {SAR_VH_RANGE}")
        deductions += 0.10

    quality_score = max(0.0, min(1.0, 1.0 - deductions))

    return {
        "passes": True,
        "quality_score": round(quality_score, 3),
        "flags": flags,
        "rejection_reason": None,
    }


# ---------------------------------------------------------------------------
# Collection-level filtering
# ---------------------------------------------------------------------------

def filter_observations(
    observations: List[Dict],
    max_cloud_pct: float = DEFAULT_MAX_CLOUD_PCT,
) -> Dict:
    """
    Filter a list of observations, separating passing from rejected.

    Returns:
    {
        "accepted": [obs, ...],
        "rejected": [(obs, reason), ...],
        "acceptance_rate": float,
        "quality_note": str | None
    }
    """
    accepted = []
    rejected = []

    for obs in observations:
        quality = check_observation_quality(obs, max_cloud_pct=max_cloud_pct)
        obs["data_quality_score"] = quality["quality_score"]
        obs["quality_flags"] = quality["flags"]

        if quality["passes"]:
            accepted.append(obs)
        else:
            rejected.append((obs, quality["rejection_reason"]))

    total = len(observations)
    acceptance_rate = len(accepted) / total if total > 0 else 0.0

    note = None
    if acceptance_rate < 0.5 and total > 0:
        note = (
            f"Only {len(accepted)}/{total} observations passed quality filters "
            f"(acceptance rate: {acceptance_rate*100:.0f}%). "
            "Results may be less reliable."
        )

    return {
        "accepted": accepted,
        "rejected": rejected,
        "acceptance_rate": round(acceptance_rate, 3),
        "quality_note": note,
    }


def compute_temporal_quality_score(
    observation_count: int,
    min_required: int = 3,
    ideal_count: int = 8,
) -> float:
    """
    Score data temporal completeness: 0.0 (none) → 1.0 (ideal or more).
    """
    if observation_count == 0:
        return 0.0
    if observation_count < min_required:
        return round(observation_count / min_required * 0.5, 3)
    return round(min(1.0, observation_count / ideal_count), 3)
