# System Architecture

## Overview

The Crop Health Platform is a modular, event-driven agricultural intelligence system. Each module can be replaced, upgraded, or scaled independently.

## Data Flow

```
Satellite Sources (GEE)
   Sentinel-2 (optical)
   Sentinel-1 (SAR)
   Landsat (historical)
         ↓
Geospatial Pipeline
   Cloud masking → Index calculation → Field aggregation
         ↓
Feature Engineering
   Temporal features → Baseline comparison → Anomaly scores
         ↓
Stress Engine (Layer A + Layer B)
   Rule-based (z-score) + ML classifier (Random Forest → Gradient Boost)
         ↓
Driver Attribution
   Water / Nutrient / Pest-Disease / Vigor / Unknown
         ↓
Recommendation Engine
   Filter → Score → Context-adapt → Rank → Explain
         ↓
PostgreSQL/PostGIS
         ↓
FastAPI → Next.js Dashboard
```

## Module Boundaries

| Module | Responsibility | Replaceability |
|--------|---------------|----------------|
| `geospatial/gee/` | GEE satellite data | Replace with any satellite source |
| `ml/inference/` | Stress prediction | Replace with any sklearn-compatible model |
| `recommendation/rules/` | Intercrop scoring | Replace weights or add ML ranker |
| `backend/app/api/` | REST API | OpenAPI-compatible |
| `frontend/` | Dashboard UI | Any React-compatible framework |

## Background Processing

Long-running operations (satellite acquisition, ML inference) run as Celery tasks.

```
POST /fields/{id}/analyze
   → Creates ProcessingJob (QUEUED)
   → Dispatches Celery task
   → Returns job_id

GET /jobs/{job_id}
   → Returns QUEUED | RUNNING | COMPLETED | FAILED
   → Includes current_step and progress_pct for UI display
```

## Security Model

- JWT Bearer authentication
- Role-based access: ADMIN > AGRONOMIST > FIELD_OFFICER > FARMER > RESEARCHER > VIEWER
- Farmers can only access their own fields (row-level isolation)
- Audit log for all mutations

## Data Integrity

- Demo data is always flagged `is_demo=true`
- All predictions store model_version, feature_version, prediction_method
- Observations store source (SENTINEL2 / SENTINEL1 / LANDSAT / DEMO) and gee_image_id
- Historical baselines store observation_count to indicate reliability
