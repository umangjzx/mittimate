"""
Unit tests for the index computation pipeline (Task 3).
No GEE, no DB, no external services.
"""
import math
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

import pytest
from geospatial.indices.compute import (
    compute_indices_from_bands,
    score_observation_completeness,
    _normalise_bands,
)


class TestBandNormalisation:
    def test_sentinel2_bands_mapped(self):
        raw = {"B2": 0.05, "B3": 0.10, "B4": 0.08, "B8": 0.45, "B8A": 0.35, "B11": 0.20}
        norm = _normalise_bands(raw, "SENTINEL2")
        assert "blue"     in norm
        assert "nir"      in norm
        assert "red_edge" in norm
        assert "swir"     in norm

    def test_sentinel1_bands_mapped(self):
        raw = {"VV": -12.0, "VH": -19.0}
        norm = _normalise_bands(raw, "SENTINEL1")
        assert "vv" in norm
        assert "vh" in norm

    def test_landsat_bands_passthrough(self):
        raw = {"blue": 0.04, "green": 0.08, "red": 0.06, "nir": 0.42, "swir": 0.18}
        norm = _normalise_bands(raw, "LANDSAT8")
        assert norm["nir"] == pytest.approx(0.42)


class TestComputeIndices:
    def test_full_sentinel2_all_indices_present(self):
        raw = {
            "B2": 0.05, "B3": 0.10, "B4": 0.08,
            "B8": 0.55, "B8A": 0.35, "B11": 0.18,
        }
        result = compute_indices_from_bands(raw, "SENTINEL2")
        for key in ("ndvi", "gndvi", "evi", "savi", "ndre", "ndwi", "ndmi"):
            assert key in result, f"Missing index: {key}"
            assert result[key] is not None, f"Index {key} is None"

    def test_sentinel1_sar_indices_only(self):
        raw = {"VV": -12.5, "VH": -19.0}
        result = compute_indices_from_bands(raw, "SENTINEL1")
        assert result.get("vv") == pytest.approx(-12.5)
        assert result.get("vh") == pytest.approx(-19.0)
        assert result.get("vh_vv_ratio") is not None
        # No optical indices
        assert result.get("ndvi") is None

    def test_missing_bands_produce_none(self):
        # Only NIR and Red — should get ndvi and savi but not evi/gndvi
        raw = {"B8": 0.55, "B4": 0.10}
        result = compute_indices_from_bands(raw, "SENTINEL2")
        assert result.get("ndvi") is not None
        assert result.get("evi") is None    # needs blue
        assert result.get("gndvi") is None  # needs green
        assert result.get("ndre") is None   # needs red_edge

    def test_no_nan_in_output(self):
        # All zero bands edge case
        raw = {"B2": 0.0, "B3": 0.0, "B4": 0.0, "B8": 0.0}
        result = compute_indices_from_bands(raw, "SENTINEL2")
        for k, v in result.items():
            if v is not None:
                assert not math.isnan(v), f"NaN found for {k}"

    def test_ndvi_range(self):
        raw = {"B8": 0.70, "B4": 0.10}
        result = compute_indices_from_bands(raw, "SENTINEL2")
        assert -1.0 <= result["ndvi"] <= 1.0

    def test_indices_rounded_to_4dp(self):
        raw = {"B8": 0.666666, "B4": 0.111111, "B3": 0.099999}
        result = compute_indices_from_bands(raw, "SENTINEL2")
        if result.get("ndvi") is not None:
            assert len(str(result["ndvi"]).split(".")[-1]) <= 4


class TestQualityScoring:
    def test_full_optical_and_sar_scores_high(self):
        indices = {
            "ndvi": 0.65, "gndvi": 0.55, "evi": 0.50, "savi": 0.62,
            "ndre": 0.40, "ndwi": 0.10, "ndmi": 0.15,
            "vv": -12.0, "vh": -19.0, "vh_vv_ratio": -7.0,
        }
        score = score_observation_completeness(indices)
        assert score >= 0.90

    def test_optical_only_scores_075(self):
        indices = {
            "ndvi": 0.65, "gndvi": 0.55, "evi": 0.50, "savi": 0.62,
            "ndre": 0.40, "ndwi": 0.10, "ndmi": 0.15,
        }
        score = score_observation_completeness(indices)
        assert pytest.approx(score, abs=0.02) == 0.75

    def test_empty_scores_zero(self):
        score = score_observation_completeness({})
        assert score == 0.0

    def test_score_in_range(self):
        indices = {"ndvi": 0.5, "gndvi": None, "evi": 0.4}
        score = score_observation_completeness(indices)
        assert 0.0 <= score <= 1.0
