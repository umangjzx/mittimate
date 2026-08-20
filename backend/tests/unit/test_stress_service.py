"""
Unit tests for the Phase 3 stress engine helpers.
Pure Python — no database required.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from datetime import date, datetime, timedelta, timezone

import pytest

from ml.inference.stress_predictor import predict_stress_rule_based
from app.services.feature_service import (
    assemble_feature_vector,
    encode_growth_stage,
    latest_non_null,
    cumulative_rainfall,
)
from app.services.alert_service import is_alert_suppressed
from app.services.baseline_service import _growth_period
from ml.training.train_stress_model import FEATURE_COLUMNS


# ---------------------------------------------------------------------------
# Rule-based prediction — one case per stress class
# ---------------------------------------------------------------------------

class TestRuleBasedPredictionByClass:
    def test_healthy(self):
        result = predict_stress_rule_based(
            ndvi_z_score=0.5, ndmi_z_score=0.2, ndre_z_score=0.1,
            ndvi_consecutive_declines=0,
        )
        assert result["stress_class"] == "HEALTHY"
        assert result["stress_driver"] == "NONE"

    def test_mild_stress(self):
        result = predict_stress_rule_based(
            ndvi_z_score=-1.2, ndmi_z_score=-0.3, ndre_z_score=-0.2,
            ndvi_consecutive_declines=1,
        )
        assert result["stress_class"] == "MILD_STRESS"

    def test_moderate_stress(self):
        result = predict_stress_rule_based(
            ndvi_z_score=-1.7, ndmi_z_score=-0.5, ndre_z_score=-0.3,
            ndvi_consecutive_declines=2,
        )
        assert result["stress_class"] == "MODERATE_STRESS"

    def test_severe_stress(self):
        result = predict_stress_rule_based(
            ndvi_z_score=-2.5, ndmi_z_score=-1.8, ndre_z_score=-1.5,
            ndvi_consecutive_declines=4,
        )
        assert result["stress_class"] == "SEVERE_STRESS"

    def test_no_data(self):
        result = predict_stress_rule_based(
            ndvi_z_score=None, ndmi_z_score=None, ndre_z_score=None,
        )
        assert result["stress_class"] == "NO_DATA"


# ---------------------------------------------------------------------------
# Driver attribution
# ---------------------------------------------------------------------------

class TestDriverAttribution:
    def test_water_stress_driver(self):
        result = predict_stress_rule_based(
            ndvi_z_score=-1.8, ndmi_z_score=-1.5, ndre_z_score=-0.2,
            ndvi_consecutive_declines=2,
            rainfall_anomaly_pct=-25,
        )
        assert result["stress_driver"] == "WATER_STRESS"

    def test_nutrient_stress_driver(self):
        result = predict_stress_rule_based(
            ndvi_z_score=-1.6, ndmi_z_score=0.1, ndre_z_score=-1.4,
            ndvi_consecutive_declines=2,
        )
        assert result["stress_driver"] == "NUTRIENT_STRESS"

    def test_possible_pest_disease_driver(self):
        # Sudden severe decline with few consecutive-decline observations
        # and no water/nutrient evidence should be flagged as possible pest/disease.
        result = predict_stress_rule_based(
            ndvi_z_score=-2.2, ndmi_z_score=-0.2, ndre_z_score=-0.3,
            ndvi_consecutive_declines=1,
        )
        assert result["stress_driver"] == "POSSIBLE_PEST_DISEASE"

    def test_healthy_has_none_driver(self):
        result = predict_stress_rule_based(
            ndvi_z_score=0.8, ndmi_z_score=0.5, ndre_z_score=0.3,
        )
        assert result["stress_driver"] == "NONE"


# ---------------------------------------------------------------------------
# Alert deduplication (pure cooldown decision)
# ---------------------------------------------------------------------------

class TestAlertDeduplication:
    def test_no_previous_alert_not_suppressed(self):
        now = datetime(2026, 1, 15, tzinfo=timezone.utc)
        assert is_alert_suppressed(None, now, cooldown_days=7) is False

    def test_within_cooldown_is_suppressed(self):
        now = datetime(2026, 1, 15, tzinfo=timezone.utc)
        last = now - timedelta(days=2)
        assert is_alert_suppressed(last, now, cooldown_days=7) is True

    def test_outside_cooldown_not_suppressed(self):
        now = datetime(2026, 1, 15, tzinfo=timezone.utc)
        last = now - timedelta(days=10)
        assert is_alert_suppressed(last, now, cooldown_days=7) is False

    def test_exactly_at_cooldown_boundary_not_suppressed(self):
        now = datetime(2026, 1, 15, tzinfo=timezone.utc)
        last = now - timedelta(days=7)
        assert is_alert_suppressed(last, now, cooldown_days=7) is False


# ---------------------------------------------------------------------------
# Feature vector completeness
# ---------------------------------------------------------------------------

class TestFeatureVectorCompleteness:
    def _sample_observations(self):
        base = date(2025, 6, 1)
        return [
            {
                "date": base + timedelta(days=i * 10),
                "ndvi": 0.6 - i * 0.02,
                "gndvi": 0.55,
                "evi": 0.45,
                "savi": 0.5,
                "ndre": 0.35,
                "ndwi": 0.1,
                "ndmi": 0.2 - i * 0.01,
                "vv": -10.0,
                "vh": -18.0,
                "vh_vv_ratio": -8.0,
                "rainfall_mm": 5.0 + i,
                "temperature_c": 28.0,
                "rainfall_anomaly_pct": -5.0,
            }
            for i in range(6)
        ]

    def test_empty_observations_returns_empty_dict(self):
        assert assemble_feature_vector([]) == {}

    def test_all_training_feature_columns_present(self):
        observations = self._sample_observations()
        baseline_stats = {
            "mean_ndvi": 0.65, "std_ndvi": 0.05,
            "mean_ndmi": 0.22, "std_ndmi": 0.04,
            "mean_ndre": 0.38, "std_ndre": 0.03,
        }
        features = assemble_feature_vector(
            observations, baseline_stats=baseline_stats, sowing_date=date(2025, 5, 1)
        )
        missing = [c for c in FEATURE_COLUMNS if c not in features]
        assert missing == [], f"Feature vector missing columns: {missing}"

    def test_days_since_sowing_and_growth_stage_computed(self):
        observations = self._sample_observations()
        sowing_date = date(2025, 5, 1)
        latest_date = observations[-1]["date"]
        features = assemble_feature_vector(observations, sowing_date=sowing_date)
        assert features["days_since_sowing"] == (latest_date - sowing_date).days
        assert features["growth_stage"] == encode_growth_stage(_growth_period(latest_date, sowing_date))

    def test_no_sowing_date_leaves_growth_stage_unknown(self):
        observations = self._sample_observations()
        features = assemble_feature_vector(observations, sowing_date=None)
        assert features["days_since_sowing"] is None
        assert features["growth_stage"] == encode_growth_stage("unknown")

    def test_latest_non_null_scans_backwards(self):
        obs = [{"vv": -9.0}, {"vv": None}, {"vv": None}]
        assert latest_non_null(obs, "vv") == -9.0
        assert latest_non_null([{"vv": None}], "vv") is None

    def test_cumulative_rainfall_sums_available_values(self):
        obs = [{"rainfall_mm": 5.0}, {"rainfall_mm": None}, {"rainfall_mm": 3.5}]
        assert cumulative_rainfall(obs) == 8.5
        assert cumulative_rainfall([{"rainfall_mm": None}]) is None
