"""
Unit tests for recommendation engine rules.
These tests only depend on the pure-Python knowledge base and scoring logic —
no database, no FastAPI app, no external services required.
"""
import pytest
import sys
import os

# Add project root to path so both 'recommendation' and 'backend' packages resolve
PROJECT_ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..")
sys.path.insert(0, PROJECT_ROOT)

from recommendation.knowledge_base.agronomic_knowledge_base import (
    get_compatible_pairs,
    get_all_crops,
    KNOWLEDGE_BASE_VERSION,
    CROP_PAIRS,
)
from recommendation.rules.engine import (
    _score_pair,
    _filter_pair,
    _build_explanation,
    DEFAULT_WEIGHTS,
)


class TestKnowledgeBase:
    def test_version_is_set(self):
        assert KNOWLEDGE_BASE_VERSION is not None
        assert len(KNOWLEDGE_BASE_VERSION) > 0

    def test_all_pairs_have_required_fields(self):
        required = [
            "current_crop", "companion_crop", "overall_score",
            "source_reference", "confidence",
        ]
        for pair in CROP_PAIRS:
            for field in required:
                assert field in pair, (
                    f"Missing '{field}' in pair "
                    f"{pair.get('current_crop')}+{pair.get('companion_crop')}"
                )

    def test_scores_in_valid_range(self):
        scored_keys = [
            "water_compatibility", "nitrogen_benefit", "root_complementarity",
            "canopy_compatibility", "pest_benefit", "soil_compatibility",
            "overall_score", "drought_tolerance",
        ]
        for pair in CROP_PAIRS:
            for key in scored_keys:
                val = pair.get(key)
                if val is not None:
                    assert 0.0 <= val <= 1.0, (
                        f"{key}={val} out of [0,1] range in "
                        f"{pair['current_crop']}+{pair['companion_crop']}"
                    )

    def test_confidence_in_valid_range(self):
        for pair in CROP_PAIRS:
            c = pair.get("confidence")
            if c is not None:
                assert 0.0 <= c <= 1.0, (
                    f"confidence={c} out of range in "
                    f"{pair['current_crop']}+{pair['companion_crop']}"
                )

    def test_get_compatible_pairs_maize(self):
        pairs = get_compatible_pairs("MAIZE")
        assert len(pairs) > 0
        for p in pairs:
            assert p["current_crop"] == "MAIZE"

    def test_get_compatible_pairs_case_insensitive(self):
        lower = get_compatible_pairs("maize")
        upper = get_compatible_pairs("MAIZE")
        assert len(lower) == len(upper)

    def test_unknown_crop_returns_empty(self):
        result = get_compatible_pairs("NOTACROP_XYZ_123")
        assert result == []

    def test_all_crops_includes_known(self):
        crops = get_all_crops()
        assert "MAIZE" in crops
        assert "GROUNDNUT" in crops
        assert "SORGHUM" in crops

    def test_every_pair_has_source_type(self):
        valid_types = {"peer_reviewed", "expert", "extension", "traditional"}
        for pair in CROP_PAIRS:
            src = pair.get("source_type")
            assert src in valid_types, (
                f"source_type='{src}' not valid for "
                f"{pair['current_crop']}+{pair['companion_crop']}"
            )


class TestScoringEngine:
    def test_default_weights_sum_to_one(self):
        total = sum(DEFAULT_WEIGHTS.values())
        assert abs(total - 1.0) < 1e-6, f"Weights sum to {total}, not 1.0"

    def test_score_in_valid_range(self):
        for pair in CROP_PAIRS:
            score = _score_pair(pair, DEFAULT_WEIGHTS, stress_driver="WATER_STRESS")
            assert 0 <= score <= 100, f"Score {score} out of [0,100]"

    def test_drought_tolerant_scores_higher_under_water_stress(self):
        base = CROP_PAIRS[0].copy()
        high_drought = {**base, "drought_tolerance": 0.95}
        low_drought = {**base, "drought_tolerance": 0.10}
        s_high = _score_pair(high_drought, DEFAULT_WEIGHTS, stress_driver="WATER_STRESS")
        s_low = _score_pair(low_drought, DEFAULT_WEIGHTS, stress_driver="WATER_STRESS")
        assert s_high > s_low, (
            "High drought tolerance should score higher under WATER_STRESS"
        )

    def test_nitrogen_fixer_scores_higher_under_nutrient_stress(self):
        base = CROP_PAIRS[0].copy()
        high_n = {**base, "nitrogen_benefit": 0.95}
        low_n = {**base, "nitrogen_benefit": 0.10}
        s_high = _score_pair(high_n, DEFAULT_WEIGHTS, stress_driver="NUTRIENT_STRESS")
        s_low = _score_pair(low_n, DEFAULT_WEIGHTS, stress_driver="NUTRIENT_STRESS")
        assert s_high > s_low, (
            "High nitrogen benefit should score higher under NUTRIENT_STRESS"
        )

    def test_no_stress_uses_neutral_alignment(self):
        pair = CROP_PAIRS[0].copy()
        s_none = _score_pair(pair, DEFAULT_WEIGHTS, stress_driver=None)
        s_healthy = _score_pair(pair, DEFAULT_WEIGHTS, stress_driver="NONE")
        # Both should produce valid scores without raising
        assert 0 <= s_none <= 100
        assert 0 <= s_healthy <= 100

    def test_score_uses_all_weight_components(self):
        """All-zero pair should produce a near-zero score."""
        zero_pair = {
            "root_complementarity": 0.0,
            "nitrogen_benefit": 0.0,
            "water_compatibility": 0.0,
            "canopy_compatibility": 0.0,
            "pest_benefit": 0.0,
            "soil_compatibility": 0.0,
            "drought_tolerance": 0.0,
        }
        score = _score_pair(zero_pair, DEFAULT_WEIGHTS, stress_driver=None)
        assert score == pytest.approx(0.0, abs=5.0), (
            f"All-zero pair should score near 0, got {score}"
        )


class TestFiltering:
    def test_wrong_season_filtered(self):
        pair = {**CROP_PAIRS[0], "suitable_seasons": ["RABI"]}
        passes, reason = _filter_pair(
            pair, season="KHARIF", soil_type=None, is_water_stressed=False
        )
        assert not passes
        assert reason is not None
        assert len(reason) > 0

    def test_correct_season_passes(self):
        pair = {**CROP_PAIRS[0], "suitable_seasons": ["KHARIF"]}
        passes, reason = _filter_pair(
            pair, season="KHARIF", soil_type=None, is_water_stressed=False
        )
        assert passes
        assert reason is None

    def test_water_demanding_filtered_under_stress(self):
        pair = {**CROP_PAIRS[0], "water_compatibility": 0.2}
        passes, reason = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=True
        )
        assert not passes
        assert "water" in reason.lower()

    def test_water_tolerant_passes_under_stress(self):
        pair = {**CROP_PAIRS[0], "water_compatibility": 0.8}
        passes, _ = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=True
        )
        assert passes

    def test_none_season_constraint_always_passes(self):
        pair = {**CROP_PAIRS[0], "suitable_seasons": None}
        passes, _ = _filter_pair(
            pair, season="KHARIF", soil_type=None, is_water_stressed=False
        )
        assert passes

    def test_incompatible_soil_filtered(self):
        pair = {**CROP_PAIRS[0], "suitable_soil_types": ["sandy_loam"]}
        passes, reason = _filter_pair(
            pair, season=None, soil_type="black_cotton_soil", is_water_stressed=False
        )
        assert not passes

    def test_none_soil_type_constraint_passes_any_soil(self):
        pair = {**CROP_PAIRS[0], "suitable_soil_types": None}
        passes, _ = _filter_pair(
            pair, season=None, soil_type="any_soil_type_here", is_water_stressed=False
        )
        assert passes

    # ---- Rainfall deficit filter ----

    def test_thirsty_crop_filtered_under_severe_rainfall_deficit(self):
        pair = {**CROP_PAIRS[0], "min_rainfall_mm": 500}
        passes, reason = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=False,
            rainfall_anomaly_pct=-40, field_annual_rainfall_mm=1000,  # 500 > 1000*0.4
        )
        assert not passes
        assert "rainfall" in reason.lower()

    def test_low_water_crop_passes_under_severe_rainfall_deficit(self):
        pair = {**CROP_PAIRS[0], "min_rainfall_mm": 300}
        passes, _ = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=False,
            rainfall_anomaly_pct=-40, field_annual_rainfall_mm=1000,  # 300 < 1000*0.4
        )
        assert passes

    def test_rainfall_filter_inactive_without_severe_deficit(self):
        pair = {**CROP_PAIRS[0], "min_rainfall_mm": 900}
        passes, _ = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=False,
            rainfall_anomaly_pct=-10, field_annual_rainfall_mm=1000,  # deficit not severe
        )
        assert passes

    def test_rainfall_filter_inactive_without_annual_rainfall_data(self):
        pair = {**CROP_PAIRS[0], "min_rainfall_mm": 900}
        passes, _ = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=False,
            rainfall_anomaly_pct=-40, field_annual_rainfall_mm=None,
        )
        assert passes

    # ---- Region filter ----

    def test_geographic_region_mismatch_filtered(self):
        pair = {**CROP_PAIRS[0], "suitable_regions": ["Nashik", "Pune"]}
        passes, reason = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=False,
            district="Nagpur", state="Maharashtra",
        )
        assert not passes
        assert "region" in reason.lower()

    def test_geographic_region_match_passes(self):
        pair = {**CROP_PAIRS[0], "suitable_regions": ["Nashik", "Pune"]}
        passes, _ = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=False,
            district="Nashik", state="Maharashtra",
        )
        assert passes

    def test_category_region_tags_are_not_enforced_against_district(self):
        pair = {**CROP_PAIRS[0], "suitable_regions": ["dryland"]}
        passes, _ = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=False,
            district="Nagpur", state="Maharashtra",
        )
        assert passes

    def test_none_region_constraint_always_passes(self):
        pair = {**CROP_PAIRS[0], "suitable_regions": None}
        passes, _ = _filter_pair(
            pair, season=None, soil_type=None, is_water_stressed=False,
            district="Anywhere",
        )
        assert passes


class TestExplanationBuilder:
    def test_explanation_returns_list(self):
        pair = CROP_PAIRS[0]
        result = _build_explanation(pair, score=85.0, stress_driver="WATER_STRESS")
        assert isinstance(result, list)
        assert len(result) > 0

    def test_explanation_mentions_drought_under_water_stress(self):
        high_drought_pair = {**CROP_PAIRS[0], "drought_tolerance": 0.90}
        result = _build_explanation(
            high_drought_pair, score=85.0, stress_driver="WATER_STRESS"
        )
        combined = " ".join(result).lower()
        assert "drought" in combined or "water" in combined, (
            "Explanation should mention drought/water under WATER_STRESS"
        )

    def test_explanation_fallback_for_low_scores(self):
        weak_pair = {
            "root_complementarity": 0.3,
            "nitrogen_benefit": 0.2,
            "water_compatibility": 0.3,
            "canopy_compatibility": 0.3,
            "pest_benefit": 0.2,
            "drought_tolerance": 0.3,
        }
        result = _build_explanation(weak_pair, score=32.0, stress_driver=None)
        assert isinstance(result, list)
        assert len(result) >= 1  # fallback reason always added
