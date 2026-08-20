"""
Unit tests for temporal feature engineering and anomaly detection.
"""
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
from ml.features.temporal_features import (
    build_temporal_features,
    compute_anomaly_scores,
    classify_stress_from_z_score,
    _count_consecutive_declines,
)


class TestBuildTemporalFeatures:
    def test_empty_observations(self):
        result = build_temporal_features([])
        assert result == {}

    def test_single_observation(self):
        obs = [{"date": "2024-07-01", "ndvi": 0.65}]
        result = build_temporal_features(obs)
        assert result["ndvi_count"] == 1
        assert result["ndvi_mean"] == pytest.approx(0.65)

    def test_trend_detection(self):
        obs = [
            {"date": f"2024-07-0{i}", "ndvi": 0.7 - i * 0.05}
            for i in range(1, 5)
        ]
        result = build_temporal_features(obs)
        # Declining trend → negative slope
        assert result["ndvi_slope"] < 0

    def test_consecutive_declines(self):
        obs = [
            {"date": "2024-07-01", "ndvi": 0.70},
            {"date": "2024-07-08", "ndvi": 0.65},
            {"date": "2024-07-15", "ndvi": 0.60},
            {"date": "2024-07-22", "ndvi": 0.55},
        ]
        result = build_temporal_features(obs)
        assert result["ndvi_consecutive_declines"] == 3

    def test_no_declines(self):
        obs = [
            {"date": "2024-07-01", "ndvi": 0.50},
            {"date": "2024-07-08", "ndvi": 0.60},
            {"date": "2024-07-15", "ndvi": 0.70},
        ]
        result = build_temporal_features(obs)
        assert result["ndvi_consecutive_declines"] == 0

    def test_handles_none_values(self):
        obs = [
            {"date": "2024-07-01", "ndvi": 0.65},
            {"date": "2024-07-08", "ndvi": None},
            {"date": "2024-07-15", "ndvi": 0.60},
        ]
        # Should not raise
        result = build_temporal_features(obs)
        assert "ndvi_count" in result


class TestAnomalyScores:
    def test_z_score_calculation(self):
        current = {"ndvi": 0.48}
        baseline = {"mean_ndvi": 0.63, "std_ndvi": 0.06}
        result = compute_anomaly_scores(current, baseline, indices=["ndvi"])
        # z = (0.48 - 0.63) / 0.06 = -2.5
        assert result["ndvi_z_score"] == pytest.approx(-2.5)

    def test_zero_std_returns_zero(self):
        current = {"ndvi": 0.60}
        baseline = {"mean_ndvi": 0.60, "std_ndvi": 0.0}
        result = compute_anomaly_scores(current, baseline, indices=["ndvi"])
        assert result["ndvi_z_score"] == 0.0

    def test_missing_value_returns_none(self):
        result = compute_anomaly_scores({}, {}, indices=["ndvi"])
        assert result["ndvi_z_score"] is None


class TestClassifyStress:
    def test_healthy(self):
        assert classify_stress_from_z_score(0.5) == "HEALTHY"
        assert classify_stress_from_z_score(-0.9) == "HEALTHY"

    def test_mild(self):
        assert classify_stress_from_z_score(-1.2) == "MILD_STRESS"

    def test_moderate(self):
        assert classify_stress_from_z_score(-1.7) == "MODERATE_STRESS"

    def test_severe(self):
        assert classify_stress_from_z_score(-2.5) == "SEVERE_STRESS"

    def test_no_data(self):
        assert classify_stress_from_z_score(None) == "NO_DATA"

    def test_custom_thresholds(self):
        result = classify_stress_from_z_score(
            -1.5, threshold_mild=-1.0, threshold_moderate=-2.0, threshold_severe=-3.0
        )
        assert result == "MILD_STRESS"
