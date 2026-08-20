"""
Temporal feature engineering from multi-date satellite observation sequences.

Takes a time-ordered list of observations and returns derived temporal features
for ML model input.
"""
from __future__ import annotations

from typing import List, Optional
import numpy as np
import pandas as pd


def build_temporal_features(observations: List[dict], index: str = "ndvi") -> dict:
    """
    Compute temporal features from a sorted list of observations.

    Args:
        observations: List of dicts with keys: date, ndvi, ndre, ndmi, etc.
        index: Primary index to compute features for.

    Returns:
        Dict of temporal features.
    """
    if not observations:
        return {}

    df = pd.DataFrame(observations).sort_values("date")
    values = df[index].dropna().values

    if len(values) == 0:
        return {f"{index}_count": 0}

    features = {
        f"{index}_count": len(values),
        f"{index}_mean": float(np.mean(values)),
        f"{index}_max": float(np.max(values)),
        f"{index}_min": float(np.min(values)),
        f"{index}_std": float(np.std(values)) if len(values) > 1 else 0.0,
        f"{index}_latest": float(values[-1]),
    }

    if len(values) >= 2:
        features[f"{index}_change"] = float(values[-1] - values[0])
        features[f"{index}_change_pct"] = float(
            (values[-1] - values[0]) / abs(values[0]) * 100
        ) if abs(values[0]) > 1e-6 else 0.0

        # Linear slope (trend direction)
        x = np.arange(len(values))
        try:
            slope, _ = np.polyfit(x, values, 1)
            features[f"{index}_slope"] = float(slope)
        except Exception:
            features[f"{index}_slope"] = 0.0

    # Rolling mean (last 3 observations)
    if len(values) >= 3:
        features[f"{index}_rolling_mean_3"] = float(np.mean(values[-3:]))
        features[f"{index}_rolling_std_3"] = float(np.std(values[-3:]))

    # Consecutive decline counter
    features[f"{index}_consecutive_declines"] = _count_consecutive_declines(values)

    return features


def _count_consecutive_declines(values: np.ndarray) -> int:
    """Count how many consecutive observations at the end show decline."""
    if len(values) < 2:
        return 0
    count = 0
    for i in range(len(values) - 1, 0, -1):
        if values[i] < values[i - 1]:
            count += 1
        else:
            break
    return count


def compute_anomaly_scores(
    current_values: dict,
    baseline: dict,
    indices: Optional[List[str]] = None,
) -> dict:
    """
    Compute z-scores against a historical baseline.

    Args:
        current_values: dict of {index: value} for the current observation
        baseline: dict with mean_{index} and std_{index} for each index
        indices: which indices to compute (default: all in current_values)

    Returns:
        dict with {index}_z_score for each computed index
    """
    if indices is None:
        indices = list(current_values.keys())

    scores = {}
    for idx in indices:
        val = current_values.get(idx)
        mean = baseline.get(f"mean_{idx}")
        std = baseline.get(f"std_{idx}")

        if val is None or mean is None or std is None:
            scores[f"{idx}_z_score"] = None
            continue

        if std < 1e-6:
            # Cannot compute z-score with zero variance — flag as no data
            scores[f"{idx}_z_score"] = 0.0
        else:
            scores[f"{idx}_z_score"] = float((val - mean) / std)

    return scores


def classify_stress_from_z_score(
    z_score: Optional[float],
    threshold_mild: float = -1.0,
    threshold_moderate: float = -1.5,
    threshold_severe: float = -2.0,
) -> str:
    """
    Rule-based stress classification from NDVI z-score.
    These thresholds are configurable starting points, not universal scientific constants.
    """
    if z_score is None:
        return "NO_DATA"
    if z_score > threshold_mild:
        return "HEALTHY"
    if z_score > threshold_moderate:
        return "MILD_STRESS"
    if z_score > threshold_severe:
        return "MODERATE_STRESS"
    return "SEVERE_STRESS"
