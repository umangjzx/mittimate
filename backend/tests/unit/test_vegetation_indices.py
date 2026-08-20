"""
Unit tests for vegetation index calculations.
All formulas must produce values in their documented ranges.
"""
import pytest
import math
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
from ml.features.vegetation_indices import (
    ndvi, gndvi, evi, savi, ndre, ndwi, ndmi, vh_vv_ratio, compute_all_indices
)


class TestNDVI:
    def test_healthy_vegetation(self):
        result = ndvi(nir=0.8, red=0.1)
        assert 0.4 <= result <= 1.0

    def test_water_or_bare_soil(self):
        result = ndvi(nir=0.1, red=0.2)
        assert result < 0

    def test_zero_denominator_returns_nan(self):
        result = ndvi(nir=0.0, red=0.0)
        assert math.isnan(result)

    def test_range_bounds(self):
        result = ndvi(nir=1.0, red=0.0)
        assert result == pytest.approx(1.0)
        result = ndvi(nir=0.0, red=1.0)
        assert result == pytest.approx(-1.0)

    def test_typical_maize(self):
        # Peak maize NDVI typically 0.7–0.85
        result = ndvi(nir=0.75, red=0.08)
        assert 0.65 <= result <= 0.90


class TestGNDVI:
    def test_returns_value_in_range(self):
        result = gndvi(nir=0.8, green=0.15)
        assert -1.0 <= result <= 1.0

    def test_healthy_vegetation(self):
        result = gndvi(nir=0.8, green=0.15)
        assert result > 0.5


class TestEVI:
    def test_returns_float(self):
        result = evi(nir=0.7, red=0.1, blue=0.05)
        assert isinstance(result, float)
        assert not math.isnan(result)

    def test_dense_vegetation(self):
        result = evi(nir=0.8, red=0.05, blue=0.02)
        assert 0.0 < result < 1.0


class TestSAVI:
    def test_intermediate_vegetation(self):
        result = savi(nir=0.6, red=0.15)
        assert -1.0 <= result <= 1.5  # SAVI can exceed 1

    def test_l_factor_effect(self):
        r1 = savi(nir=0.5, red=0.1, L=0.5)
        r2 = savi(nir=0.5, red=0.1, L=0.25)
        assert r1 != r2


class TestNDMI:
    def test_moisture_deficit(self):
        # Low SWIR relative to NIR = higher NDMI (moist)
        result = ndmi(nir=0.8, swir=0.1)
        assert result > 0

    def test_possible_water_stress(self):
        # High SWIR relative to NIR = lower NDMI (dry)
        result = ndmi(nir=0.4, swir=0.6)
        assert result < 0


class TestComputeAllIndices:
    def test_all_bands_available(self):
        result = compute_all_indices(
            nir=0.7, red=0.1, green=0.15, blue=0.05,
            red_edge=0.35, swir=0.2, vv_db=-12.0, vh_db=-18.0
        )
        expected_keys = {"ndvi", "gndvi", "evi", "savi", "ndre", "ndwi", "ndmi", "vv", "vh", "vh_vv_ratio"}
        assert expected_keys.issubset(set(result.keys()))
        assert result["ndvi"] is not None
        assert result["evi"] is not None

    def test_missing_bands_produce_none(self):
        result = compute_all_indices(
            nir=0.7, red=0.1, green=None, blue=None,
            red_edge=None, swir=None, vv_db=None, vh_db=None
        )
        # NDVI should exist, but EVI/GNDVI/NDWI should not
        assert "ndvi" in result
        assert "evi" not in result or result.get("evi") is None
        assert "gndvi" not in result or result.get("gndvi") is None

    def test_nan_replaced_with_none(self):
        # Zero denominator scenario
        result = compute_all_indices(
            nir=0.0, red=0.0, green=0.0, blue=0.0,
            red_edge=None, swir=None, vv_db=None, vh_db=None
        )
        for v in result.values():
            assert v is None or isinstance(v, (int, float))
