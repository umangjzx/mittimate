"""
Unit tests for field geometry validation.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

import pytest

# Detect whether Shapely is available — tests that require it are skipped otherwise
try:
    import shapely  # noqa: F401
    SHAPELY_AVAILABLE = True
except ImportError:
    SHAPELY_AVAILABLE = False

from geospatial.preprocessing.geometry import validate_field_geometry, compute_area_ha


# Valid Maharashtra field polygon
VALID_POLYGON = {
    "type": "Polygon",
    "coordinates": [[
        [73.780, 20.010],
        [73.800, 20.010],
        [73.800, 19.995],
        [73.780, 19.995],
        [73.780, 20.010],
    ]],
}

TINY_POLYGON = {
    "type": "Polygon",
    "coordinates": [[
        [73.780000, 20.010000],
        [73.780001, 20.010000],
        [73.780001, 20.010001],
        [73.780000, 20.010001],
        [73.780000, 20.010000],
    ]],
}


class TestGeometryValidation:
    def test_valid_polygon_passes(self):
        result = validate_field_geometry(VALID_POLYGON)
        assert result.is_valid
        assert not result.errors

    @pytest.mark.skipif(not SHAPELY_AVAILABLE, reason="Shapely not installed")
    def test_area_computed(self):
        result = validate_field_geometry(VALID_POLYGON)
        assert result.area_ha is not None
        assert result.area_ha > 0

    @pytest.mark.skipif(not SHAPELY_AVAILABLE, reason="Shapely not installed")
    def test_centroid_computed(self):
        result = validate_field_geometry(VALID_POLYGON)
        assert result.centroid is not None
        lon, lat = result.centroid
        assert 73.77 < lon < 73.81
        assert 19.99 < lat < 20.02

    @pytest.mark.skipif(not SHAPELY_AVAILABLE, reason="Shapely not installed")
    def test_bbox_computed(self):
        result = validate_field_geometry(VALID_POLYGON)
        assert result.bbox is not None
        assert len(result.bbox) == 4

    def test_wrong_type_fails(self):
        geojson = {"type": "Point", "coordinates": [73.78, 20.01]}
        result = validate_field_geometry(geojson)
        assert not result.is_valid
        assert any("Polygon" in e for e in result.errors)

    @pytest.mark.skipif(not SHAPELY_AVAILABLE, reason="Shapely not installed — coordinate range check requires it")
    def test_out_of_range_longitude_fails(self):
        bad = {
            "type": "Polygon",
            "coordinates": [[
                [190.0, 20.0], [191.0, 20.0],
                [191.0, 21.0], [190.0, 21.0],
                [190.0, 20.0],
            ]],
        }
        result = validate_field_geometry(bad)
        assert not result.is_valid
        assert any("Longitude" in e for e in result.errors)

    def test_tiny_field_does_not_raise(self):
        result = validate_field_geometry(TINY_POLYGON)
        # Should not raise regardless of Shapely availability
        assert isinstance(result.is_valid, bool)


class TestAreaComputation:
    def test_returns_float(self):
        area = compute_area_ha(VALID_POLYGON)
        if area is not None:  # None if shapely not installed
            assert isinstance(area, float)
            assert area > 0
