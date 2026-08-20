# Database Architecture

## Technology

PostgreSQL 15 + PostGIS 3.3

## Key Design Decisions

- All primary keys are UUID (globally unique, safe for distributed systems)
- Field geometries stored as PostGIS POLYGON in WGS84 (SRID 4326)
- Spatial index automatically created on field.geometry
- All predictions track model_version and feature_version for reproducibility
- Demo data rows are flagged with is_demo=true (never mixed with production)
- Soft audit trail via AuditLog model

## Tables

| Table | Purpose |
|-------|---------|
| users | Platform accounts (all roles) |
| farmers | Farmer profile linked to user |
| fields | Agricultural plots with PostGIS geometry |
| satellite_observations | Per-field, per-date satellite index values |
| historical_baselines | Statistical baselines for anomaly detection |
| stress_predictions | ML + rule-based stress assessments |
| recommendations | Ranked intercrop recommendations |
| agronomic_rules | Crop compatibility knowledge base |
| processing_jobs | Background job tracking |
| alerts | Field-level alerts with cooldown |
| model_versions | ML model registry |
| audit_logs | Security audit trail |

## PostGIS Spatial Queries

Field lookup by bounding box (district query):
```sql
SELECT * FROM fields
WHERE ST_Within(geometry, ST_MakeEnvelope(lon1, lat1, lon2, lat2, 4326));
```

Field area in hectares:
```sql
SELECT ST_Area(ST_Transform(geometry, 32643)) / 10000 AS area_ha FROM fields;
```

Nearby fields:
```sql
SELECT * FROM fields
WHERE ST_DWithin(geometry::geography, ST_SetSRID(ST_Point(lon, lat), 4326)::geography, 5000);
```

## Indexes

Mandatory performance indexes:
- `fields.geometry` — spatial index (auto-created by PostGIS)
- `fields.district`, `fields.crop` — for district queries
- `satellite_observations.field_id`, `observation_date` — for time series
- `stress_predictions.field_id`, `prediction_date` — for latest prediction lookup
- `processing_jobs.status` — for queue monitoring

## Migrations

Run with Alembic:
```bash
cd backend
alembic upgrade head
```
