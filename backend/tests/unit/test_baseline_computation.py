"""
Unit tests for baseline computation helpers.
Pure Python — no database required.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

import pytest
from datetime import date
from app.services.baseline_service import (
    _growth_period,
    _safe_stats,
    MIN_OBS_FOR_BASELINE,
    IDEAL_OBS_FOR_BASELINE,
)


class TestGrowthPeriod:
    def test_early_period(self):
        sowing = date(2024, 6, 1)
        obs    = date(2024, 6, 20)  # 19 days after sowing
        assert _growth_period(obs, sowing) == "early"

    def test_mid_period(self):
        sowing = date(2024, 6, 1)
        obs    = date(2024, 7, 15)  # 44 days
        assert _growth_period(obs, sowing) == "mid"

    def test_late_period(self):
        sowing = date(2024, 6, 1)
        obs    = date(2024, 9, 1)   # 92 days
        assert _growth_period(obs, sowing) == "late"

    def test_mature_period(self):
        sowing = date(2024, 6, 1)
        obs    = date(2024, 10, 10)  # 131 days
        assert _growth_period(obs, sowing) == "mature"

    def test_pre_sowing(self):
        sowing = date(2024, 6, 15)
        obs    = date(2024, 6, 10)  # before sowing
        assert _growth_period(obs, sowing) == "pre_sowing"

    def test_no_sowing_date_returns_unknown(self):
        obs = date(2024, 7, 1)
        assert _growth_period(obs, None) == "unknown"

    def test_sowing_day_itself_is_early(self):
        sowing = date(2024, 6, 1)
        assert _growth_period(sowing, sowing) == "early"


class TestSafeStats:
    def test_typical_values(self):
        vals = [0.50, 0.55, 0.60, 0.52, 0.48, 0.58, 0.53, 0.61]
        stats = _safe_stats(vals)
        assert stats["mean"] is not None
        assert stats["std"]  is not None
        assert stats["p10"]  is not None
        assert stats["p90"]  is not None
        assert stats["p10"] <= stats["mean"] <= stats["p90"]

    def test_single_value_returns_mean_only(self):
        stats = _safe_stats([0.65])
        assert stats["mean"] == pytest.approx(0.65)
        assert stats["std"]  is None
        assert stats["p10"]  is None

    def test_empty_list(self):
        stats = _safe_stats([])
        assert stats["mean"] is None
        assert stats["std"]  is None

    def test_none_values_filtered(self):
        vals = [0.50, None, 0.60, None, 0.55]
        stats = _safe_stats(vals)
        assert stats["mean"] is not None
        assert pytest.approx(stats["mean"], abs=0.01) == 0.55

    def test_two_values_gives_std(self):
        stats = _safe_stats([0.40, 0.60])
        assert stats["std"] is not None
        assert stats["std"] > 0

    def test_p10_lte_p90(self):
        vals = [0.3 + i * 0.05 for i in range(12)]
        stats = _safe_stats(vals)
        assert stats["p10"] <= stats["p90"]

    def test_constants_sensible(self):
        assert MIN_OBS_FOR_BASELINE >= 2
        assert IDEAL_OBS_FOR_BASELINE > MIN_OBS_FOR_BASELINE


class TestCloudFilter:
    """Unit tests for cloud filtering logic."""

    def test_high_cloud_rejected(self):
        from geospatial.preprocessing.cloud_filter import check_observation_quality
        obs = {"cloud_percentage": 45.0, "ndvi": 0.50}
        result = check_observation_quality(obs, max_cloud_pct=30.0)
        assert result["passes"] is False
        assert result["rejection_reason"] is not None

    def test_low_cloud_passes(self):
        from geospatial.preprocessing.cloud_filter import check_observation_quality
        obs = {"cloud_percentage": 5.0, "ndvi": 0.65, "valid_pixel_pct": 0.95}
        result = check_observation_quality(obs, max_cloud_pct=30.0)
        assert result["passes"] is True
        assert result["quality_score"] > 0.8

    def test_out_of_range_ndvi_flagged(self):
        from geospatial.preprocessing.cloud_filter import check_observation_quality
        obs = {"cloud_percentage": 2.0, "ndvi": -0.25}
        result = check_observation_quality(obs)
        assert result["passes"] is True  # not rejected, but flagged
        assert any("NDVI" in f for f in result["flags"])

    def test_zero_valid_pixels_rejected(self):
        from geospatial.preprocessing.cloud_filter import check_observation_quality
        obs = {"cloud_percentage": 5.0, "valid_pixel_pct": 0.10, "ndvi": 0.40}
        result = check_observation_quality(obs, min_valid_pixel_pct=0.30)
        assert result["passes"] is False

    def test_filter_batch_returns_accepted_rejected(self):
        from geospatial.preprocessing.cloud_filter import filter_observations
        obs_list = [
            {"cloud_percentage": 5.0,  "ndvi": 0.65},
            {"cloud_percentage": 50.0, "ndvi": 0.30},  # should be rejected
            {"cloud_percentage": 10.0, "ndvi": 0.70},
        ]
        result = filter_observations(obs_list, max_cloud_pct=30.0)
        assert len(result["accepted"]) == 2
        assert len(result["rejected"]) == 1
        assert result["acceptance_rate"] == pytest.approx(2 / 3, abs=0.01)

    def test_temporal_quality_score(self):
        from geospatial.preprocessing.cloud_filter import compute_temporal_quality_score
        assert compute_temporal_quality_score(0)  == 0.0
        # 3 obs / 3 minimum = 0.5 base weight, exact value depends on formula
        score_3 = compute_temporal_quality_score(3)
        assert 0.3 <= score_3 <= 0.7, f"Expected 3 obs to score 0.3–0.7, got {score_3}"
        score_8 = compute_temporal_quality_score(8)
        assert score_8 == pytest.approx(1.0, abs=0.05)
        assert compute_temporal_quality_score(20) == pytest.approx(1.0)
