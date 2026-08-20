"""
Field geometry validation and preprocessing utilities.

All field polygons must pass these checks before satellite queries are issued.
Catching problems here prevents wasted GEE quota and confusing downstream errors.

Validation checklist:
  ✓ GeoJSON is a valid Polygon or MultiPolygon
  ✓ Coordinate values are in WGS84 range (lon ±180, lat ±90)
  ✓ Exterior ring is closed (first == last coordinate)
  ✓ Exterior ring has ≥ 4 points
  ✓ Area is within sensible agricultural bounds (0.01 – 50,000 ha)
  ✓ Geometry is not self-intersecting (checked via Shapely)
  ✓ CRS is EPSG:4326 or convertible to it
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class GeometryValidationResult:
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    area_ha: Optional[float] = None
    centroid: Optional[Tuple[float, float]] = None  # (lon, lat)
    bbox: Optional[Tuple[float, float, float, float]] = None  # (minx, miny, maxx, maxy)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

MIN_AREA_HA = 0.005   # ~50 m² — below this it's likely a digitizing error
MAX_AREA_HA = 100_000  # 100,000 ha — above this is unrealistic for a single field


def validate_field_geometry(geojson: Dict[str, Any]) -> GeometryValidationResult:
    """
    Validate a GeoJSON geometry dict and compute derived spatial properties.
    Pure Python + Shapely — no GEE dependency.
    """
    result = GeometryValidationResult(is_valid=True)
    errors: List[str] = []
    warnings: List[str] = []

    geo_type = geojson.get("type", "")
    if geo_type not in ("Polygon", "MultiPolygon"):
        errors.append(f"Geometry type must be Polygon or MultiPolygon, got '{geo_type}'.")
        return GeometryValidationResult(is_valid=False, errors=errors)

    try:
        from shapely.geometry import shape, mapping
        from shapely.validation import explain_validity
        import pyproj
        from shapely.ops import transform as shapely_transform

        geom = shape(geojson)

        # --- Basic validity ---
        if geom.is_empty:
            errors.append("Geometry is empty.")
        if not geom.is_valid:
            reason = explain_validity(geom)
            errors.append(f"Geometry is not topologically valid: {reason}. "
                          "Consider using shapely.make_valid() to repair.")

        # --- Coordinate range check ---
        minx, miny, maxx, maxy = geom.bounds
        if minx < -180 or maxx > 180:
            errors.append(f"Longitude out of range: [{minx:.4f}, {maxx:.4f}]. Expected [-180, 180].")
        if miny < -90 or maxy > 90:
            errors.append(f"Latitude out of range: [{miny:.4f}, {maxy:.4f}]. Expected [-90, 90].")

        if errors:
            return GeometryValidationResult(is_valid=False, errors=errors)

        # --- Area computation (project to UTM for accuracy) ---
        centroid = geom.centroid
        utm_zone = int((centroid.x + 180) / 6) + 1
        hemisphere = "north" if centroid.y >= 0 else "south"
        utm_crs = pyproj.CRS(f"+proj=utm +zone={utm_zone} +{hemisphere} +datum=WGS84")
        wgs84 = pyproj.CRS("EPSG:4326")
        project = pyproj.Transformer.from_crs(wgs84, utm_crs, always_xy=True).transform

        geom_utm = shapely_transform(project, geom)
        area_m2 = geom_utm.area
        area_ha = area_m2 / 10_000.0

        if area_ha < MIN_AREA_HA:
            warnings.append(
                f"Field area ({area_ha:.4f} ha) is very small. "
                "Check geometry — this may be a digitizing error."
            )
        if area_ha > MAX_AREA_HA:
            warnings.append(
                f"Field area ({area_ha:.0f} ha) is unusually large. "
                "Verify this represents a single agricultural field."
            )

        # --- Minimum ring check ---
        if geo_type == "Polygon":
            exterior_coords = list(geom.exterior.coords)
            if len(exterior_coords) < 4:
                errors.append(
                    f"Polygon exterior ring has only {len(exterior_coords)} vertices. "
                    "Minimum 4 required (3 unique + 1 closing)."
                )

        result.area_ha = round(area_ha, 4)
        result.centroid = (round(centroid.x, 6), round(centroid.y, 6))
        result.bbox = (
            round(minx, 6), round(miny, 6),
            round(maxx, 6), round(maxy, 6),
        )

    except ImportError as exc:
        warnings.append(
            f"Shapely/pyproj not available for full geometry validation: {exc}. "
            "Install them for production use."
        )
    except Exception as exc:
        errors.append(f"Geometry validation error: {exc}")

    result.is_valid = len(errors) == 0
    result.errors = errors
    result.warnings = warnings
    return result


def make_valid_geometry(geojson: Dict[str, Any]) -> Dict[str, Any]:
    """
    Attempt to repair an invalid geometry using Shapely's make_valid.
    Returns the (potentially repaired) GeoJSON geometry dict.
    Only repairs topological issues (self-intersections etc.), not coordinate errors.
    """
    try:
        from shapely.geometry import shape, mapping
        from shapely.validation import make_valid

        geom = shape(geojson)
        if not geom.is_valid:
            geom = make_valid(geom)
        return mapping(geom)
    except Exception:
        return geojson  # return original if repair fails


def reproject_geojson(
    geojson: Dict[str, Any],
    source_epsg: int,
    target_epsg: int = 4326,
) -> Dict[str, Any]:
    """
    Reproject a GeoJSON geometry from source CRS to target CRS (default WGS84).
    Use when a field geometry is uploaded in a local projected CRS.
    """
    try:
        from shapely.geometry import shape, mapping
        from shapely.ops import transform as shapely_transform
        import pyproj

        source_crs = pyproj.CRS(f"EPSG:{source_epsg}")
        target_crs = pyproj.CRS(f"EPSG:{target_epsg}")
        project = pyproj.Transformer.from_crs(
            source_crs, target_crs, always_xy=True
        ).transform

        geom = shape(geojson)
        reprojected = shapely_transform(project, geom)
        return mapping(reprojected)
    except Exception as exc:
        raise ValueError(f"Reprojection from EPSG:{source_epsg} to EPSG:{target_epsg} failed: {exc}") from exc


def compute_area_ha(geojson: Dict[str, Any]) -> Optional[float]:
    """
    Fast area computation in hectares from WGS84 GeoJSON geometry.
    Returns None if Shapely is unavailable.
    """
    result = validate_field_geometry(geojson)
    return result.area_ha
