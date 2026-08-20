import type { FieldGeometry } from "@/services/fieldService";

const METERS_PER_DEGREE_LAT = 111_320;

/**
 * A square field boundary of the given side length, centered on a point.
 * Matches the precision of this project's existing fields, which are also
 * simple ~1km squares rather than hand-traced boundaries — see
 * fields.geometry in the database.
 */
export function squareFieldGeometry(
  centerLat: number,
  centerLon: number,
  sideMeters: number
): FieldGeometry {
  const metersPerDegreeLon = METERS_PER_DEGREE_LAT * Math.cos((centerLat * Math.PI) / 180);
  const halfLat = sideMeters / 2 / METERS_PER_DEGREE_LAT;
  const halfLon = sideMeters / 2 / metersPerDegreeLon;

  const sw: [number, number] = [centerLon - halfLon, centerLat - halfLat];
  const se: [number, number] = [centerLon + halfLon, centerLat - halfLat];
  const ne: [number, number] = [centerLon + halfLon, centerLat + halfLat];
  const nw: [number, number] = [centerLon - halfLon, centerLat + halfLat];

  return {
    type: "Polygon",
    coordinates: [[sw, se, ne, nw, sw].map((p) => [p[0], p[1]])],
  };
}

/**
 * A real hand-traced field boundary from map click points.
 * Points come in as Leaflet [lat, lon] pairs (in click order); GeoJSON
 * wants [lon, lat] with the ring explicitly closed (first point repeated
 * at the end). Needs at least 3 points to form a polygon.
 */
export function drawnFieldGeometry(points: [number, number][]): FieldGeometry | null {
  if (points.length < 3) return null;
  const ring = points.map(([lat, lon]) => [lon, lat]);
  ring.push(ring[0]);
  return { type: "Polygon", coordinates: [ring] };
}
