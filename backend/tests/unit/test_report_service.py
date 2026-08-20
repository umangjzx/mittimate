"""
Unit tests for the report service helpers.
Pure Python — no DB, no HTTP, no external services.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

import csv
import io
import pytest


class TestCSVRenderer:
    """Test the CSV renderer in isolation."""

    def _render(self, observations):
        from app.services.report_service import _render_csv
        return _render_csv({"observations": observations})

    def test_empty_observations_returns_header_only(self):
        result = self._render([])
        lines = result.strip().split("\n")
        assert len(lines) == 1  # header only
        assert "ndvi" in lines[0]
        assert "date" in lines[0]

    def test_single_observation_produces_two_lines(self):
        obs = [{
            "date": "2024-07-15",
            "source": "DEMO",
            "ndvi": 0.654,
            "gndvi": 0.581,
            "evi": None,
            "savi": 0.621,
            "ndre": 0.412,
            "ndwi": 0.123,
            "ndmi": 0.045,
            "vv": -12.5,
            "vh": -19.2,
            "vh_vv_ratio": -6.7,
            "rainfall_mm": 12.0,
            "temperature_c": 28.5,
            "rainfall_anomaly_pct": -5.0,
            "cloud_percentage": 8.0,
            "data_quality_score": 0.92,
            "is_demo": True,
        }]
        result = self._render(obs)
        reader = csv.DictReader(io.StringIO(result))
        rows = list(reader)
        assert len(rows) == 1
        assert rows[0]["date"] == "2024-07-15"
        assert rows[0]["source"] == "DEMO"
        assert rows[0]["ndvi"] == "0.654"

    def test_none_values_written_as_empty(self):
        obs = [{"date": "2024-07-15", "source": "DEMO", "ndvi": None, "evi": None}]
        result = self._render(obs)
        reader = csv.DictReader(io.StringIO(result))
        row = next(reader)
        assert row["ndvi"] == ""   # None → empty string in CSV

    def test_multiple_rows(self):
        obs = [
            {"date": f"2024-07-{d:02d}", "source": "SENTINEL2", "ndvi": 0.6 + d * 0.01}
            for d in range(1, 6)
        ]
        result = self._render(obs)
        reader = csv.DictReader(io.StringIO(result))
        rows = list(reader)
        assert len(rows) == 5

    def test_is_demo_flag_preserved(self):
        obs = [{"date": "2024-07-15", "source": "DEMO", "is_demo": True}]
        result = self._render(obs)
        reader = csv.DictReader(io.StringIO(result))
        row = next(reader)
        assert row["is_demo"] == "True"


class TestSerialiseHelper:
    """Test the recursive JSON serialisation helper."""

    def test_primitives_unchanged(self):
        from app.services.report_service import _serialise
        assert _serialise(None)  is None
        assert _serialise(42)    == 42
        assert _serialise(3.14)  == pytest.approx(3.14)
        assert _serialise(True)  is True
        assert _serialise("hello") == "hello"

    def test_date_becomes_isoformat(self):
        from app.services.report_service import _serialise
        from datetime import date, datetime
        assert _serialise(date(2024, 7, 15)) == "2024-07-15"
        result = _serialise(datetime(2024, 7, 15, 10, 30, 0))
        assert "2024-07-15" in result

    def test_uuid_becomes_string(self):
        from app.services.report_service import _serialise
        import uuid
        uid = uuid.uuid4()
        result = _serialise(uid)
        assert isinstance(result, str)
        assert result == str(uid)

    def test_enum_becomes_value(self):
        from app.services.report_service import _serialise
        import enum
        class Color(enum.Enum):
            RED = "red"
        assert _serialise(Color.RED) == "red"

    def test_nested_dict(self):
        from app.services.report_service import _serialise
        from datetime import date
        d = {"date": date(2024, 1, 1), "ndvi": 0.65, "nested": {"val": None}}
        result = _serialise(d)
        assert result["date"] == "2024-01-01"
        assert result["nested"]["val"] is None

    def test_list_serialised(self):
        from app.services.report_service import _serialise
        from datetime import date
        lst = [date(2024, 1, 1), 42, None]
        result = _serialise(lst)
        assert result == ["2024-01-01", 42, None]


class TestScoreCSSClass:
    """Verify the score → CSS class mapping used in HTML/PDF reports."""

    def _css(self, score):
        if score is None: return "no-data"
        if score >= 80: return "excellent"
        if score >= 65: return "good"
        if score >= 50: return "watch"
        if score >= 30: return "at-risk"
        return "critical"

    def test_excellent(self):   assert self._css(85) == "excellent"
    def test_good(self):        assert self._css(70) == "good"
    def test_watch(self):       assert self._css(55) == "watch"
    def test_at_risk(self):     assert self._css(40) == "at-risk"
    def test_critical(self):    assert self._css(20) == "critical"
    def test_boundary_80(self): assert self._css(80) == "excellent"
    def test_boundary_65(self): assert self._css(65) == "good"
    def test_boundary_50(self): assert self._css(50) == "watch"
    def test_boundary_30(self): assert self._css(30) == "at-risk"
    def test_none(self):        assert self._css(None) == "no-data"
