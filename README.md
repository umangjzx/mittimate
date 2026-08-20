# MittiMate

**Satellite-Based Crop Stress Detection & Intercropping Advisor**

Satellite-driven crop stress monitoring and intercropping recommendation platform for Indian smallholder agriculture — built for Smart India Hackathon 2026.

> A platform that tells the truth about its own certainty: real satellite intelligence where it's confident, an explicit "no data" where it isn't, and zero fabricated accuracy numbers anywhere in the stack.

---

## What It Does

This platform answers three questions for every monitored field, using real data end-to-end — nothing hardcoded, nothing simulated:

1. **"How healthy is this crop, and why?"**
   Multi-temporal Sentinel-2 (optical), Sentinel-1 (SAR/radar), and Landsat 8/9 imagery — pulled live from Google Earth Engine — drive z-score anomaly detection against each field's own historical baseline. Radar backscatter keeps working through monsoon cloud cover, when optical indices go blind.

2. **"Is this a smoothed/learned signal too, not just fixed thresholds?"**
   A Random Forest is distilled from the rule-based classifier's own real outputs on real field data — a genuine second, learned opinion, explicitly documented as *not yet* independently validated against field ground truth (see [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md)). No accuracy number is ever reported without saying exactly what it measures.

3. **"What should the farmer do about it?"**
   A rule-based intercropping recommendation engine ranks companion crops by real agronomic compatibility — nitrogen fixation, root-depth complementarity, canopy light-sharing, water-need alignment — not generic advice.

An AI narrative layer (OpenRouter) writes plain-language explanations *of* these already-computed numbers on request — it never generates a number itself.

---

## System Architecture

```mermaid
graph TB
    subgraph Client
        Browser["Browser<br/>Next.js dashboard"]
    end

    subgraph Platform["Docker Compose stack"]
        Frontend["frontend<br/>Next.js 14 · React · Leaflet · Recharts"]
        Backend["backend<br/>FastAPI · async SQLAlchemy"]
        Worker["worker<br/>Celery — satellite pipeline, ML, reports"]
        Beat["beat<br/>Celery Beat — daily automated re-analysis"]
        Postgres[("postgres<br/>PostGIS — fields, observations,<br/>predictions, recommendations")]
        Redis[("redis<br/>Celery broker + result backend")]
    end

    subgraph External["External APIs — called live, nothing stored raw"]
        GEE["Google Earth Engine<br/>Sentinel-1/2, Landsat 8/9<br/>zonal stats + rendered thumbnails"]
        Weather["Open-Meteo<br/>rainfall, temperature, anomalies"]
        OpenRouter["OpenRouter<br/>Claude Haiku 4.5 — narrative only"]
    end

    Browser -->|HTTPS| Frontend
    Frontend -->|REST /api/v1| Backend
    Backend --> Postgres
    Backend -->|enqueue job| Redis
    Redis --> Worker
    Beat -->|daily 02:00 UTC| Redis
    Worker --> Postgres
    Worker -->|reduceRegion, getThumbURL| GEE
    Worker -->|historical + forecast| Weather
    Backend -->|narrative request| OpenRouter

    style GEE fill:#1a5f3f,color:#fff
    style Weather fill:#1a5f3f,color:#fff
    style OpenRouter fill:#1a5f3f,color:#fff
    style Postgres fill:#2d3748,color:#fff
    style Redis fill:#2d3748,color:#fff
```

**Nothing but derived numbers ever gets stored.** GEE computes NDVI/NDMI/SAR statistics server-side over a field's polygon and returns scalars — no raster imagery is downloaded or persisted. Live imagery display works the same way: the backend requests a rendered PNG from GEE and hands back a direct Google-hosted URL, on demand.

---

## Analysis Pipeline (one "Analyze" run)

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant W as Celery Worker
    participant GEE as Google Earth Engine
    participant WX as Open-Meteo
    participant DB as PostgreSQL

    U->>API: POST /fields/{id}/analyze
    API->>DB: create ProcessingJob (QUEUED)
    API-->>U: job_id
    API->>W: enqueue run_full_pipeline

    W->>DB: load field geometry
    W->>GEE: Sentinel-2/1 + Landsat, filterBounds + filterDate
    GEE-->>W: cloud-masked zonal stats (NDVI, NDMI, NDRE, VV/VH...)
    W->>WX: rainfall + temperature for centroid/date
    WX-->>W: weather snapshot + anomaly vs. climatology
    W->>DB: store SatelliteObservation rows
    W->>DB: compute/update HistoricalBaseline (min 5 obs)

    W->>W: Layer A — rule-based z-score classification
    alt distilled model available
        W->>W: Layer B — Random Forest (real features, distilled labels)
    end
    W->>DB: store StressPrediction (class, driver, confidence, evidence)
    W->>DB: generate intercropping recommendations
    W->>DB: raise alert if MODERATE+/consecutive decline

    W->>DB: mark ProcessingJob COMPLETED
    U->>API: GET /jobs/{job_id} (polled)
    API-->>U: result: stress_class, health_score, confidence
```

---

## Two-Layer Stress Classification

```mermaid
flowchart LR
    Features["Feature vector<br/>NDVI/NDMI/NDRE z-scores, temporal<br/>trend, SAR, rainfall anomaly, growth stage"]

    Features --> LayerA["Layer A — Rule-Based<br/>(always runs)"]
    LayerA --> RuleOutput["stress_class, driver,<br/>confidence, evidence"]

    Features -.->|training data, once| Distill["Knowledge distillation<br/>label = Layer A's own real output<br/>on real field data"]
    Distill --> LayerB["Layer B — Random Forest<br/>(active when trained)"]
    Features --> LayerB
    LayerB -->|smoother/live classification| RuleOutput

    RuleOutput --> Explain["SHAP / rule explanation"]
    RuleOutput --> Narrative["OpenRouter narrative layer<br/>(prose about these numbers only)"]

    style LayerA fill:#166534,color:#fff
    style LayerB fill:#854d0e,color:#fff
    style Distill fill:#7c2d12,color:#fff
```

Layer B's ceiling is Layer A's own logic — it was never shown independent field ground truth, and it never claims otherwise. Driver attribution (water/nutrient/pest) always stays rule-based. Full disclosure: [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md).

---

## Quick Start

The whole stack starts with one command — postgres, redis, backend, worker, beat, and frontend are all containerized.

```bash
git clone https://github.com/umangjzx/SIH-2026-CROP.git
cd SIH-2026-CROP
cp .env.example .env
# fill in SECRET_KEY, GEE credentials, OPENROUTER_API_KEY (optional — narrative
# layer degrades gracefully without one)

docker compose up -d postgres redis backend worker beat frontend
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| API | http://localhost:8000/api/v1 |
| API Docs (Swagger) | http://localhost:8000/docs |
| PostgreSQL/PostGIS | localhost:5433 |

Demo login: `demo@crophealth.platform` / `demo1234`

Real satellite data requires a GEE service account — see [`docs/GEO_PIPELINE.md`](docs/GEO_PIPELINE.md). Without one, `DEMO_MODE=true` uses synthetic-but-labeled data (`is_demo: true`, never mixed with real records).

---

## Feature Overview

| Area | What's real |
|---|---|
| **Satellite pipeline** | Live GEE calls — Sentinel-2 optical, Sentinel-1 SAR, Landsat 8/9 historical baseline, cloud-masked zonal statistics |
| **Satellite imagery** | On-demand true-color and NDVI-colorized composites, rendered server-side by GEE, never stored |
| **Stress detection** | Rule-based z-score classifier (always on) + distilled Random Forest, honestly labeled |
| **Recommendations** | Rule-based intercropping engine, 7 crops, real compatibility scoring with cited agronomic reasons |
| **Analytics** | Platform-wide KPIs, field health comparison, crop distribution, per-district drill-down and trends |
| **Data Quality** | Every category (observations, baselines, prediction freshness, field registration) is clickable and shows the real underlying records with a plain-English validity reason |
| **Map ↔ table sync** | Selecting a field in any table flies the map to it and highlights it; clicking the map selects the row |
| **Reports** | PDF / HTML / CSV / GeoJSON export with model provenance and a disclaimer section, generated per field |
| **AI narrative** | Click-to-generate plain-language summary of a field's real computed numbers (OpenRouter) |
| **Automation** | Celery Beat re-analyzes every field daily, unattended |
| **Admin** | Real RBAC, user management, live GEE/DB/Redis health, self-lockout protection |

---

## Project Structure

```
crop-health-platform/
├── backend/          FastAPI app — models, services, API routes, Celery workers
├── frontend/         Next.js 14 dashboard
├── ml/               Feature engineering, training, inference, SHAP explainability
├── geospatial/       GEE client, vegetation indices, cloud/geometry preprocessing
├── recommendation/   Agronomic knowledge base, compatibility rules, ranking
├── data/             Raw/processed/feature data (raster data gitignored)
├── models/           Trained model artifacts (gitignored — see docs/ML_PIPELINE.md)
├── configs/          Scoring weights, thresholds
├── docker/           Dockerfiles for backend and frontend
└── docs/             Architecture, API, ML pipeline, model card, security docs
```

---

## Engineering Principles

- Never hard-code satellite data or fabricate ML metrics — every reported number states what it actually measures
- Rule-based stress detection is always active and requires no trained model
- The distilled ML layer is labeled as distilled, not as independently validated
- Missing data is stored as `NULL` and surfaced as `NO_DATA` — never guessed
- Demo data (`is_demo: true`) is never mixed with real records, anywhere in the stack
- Every prediction carries a confidence score, model version, and human-readable explanation

---

## Documentation

| Document | Description |
|---|---|
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Full system design and data flows |
| [API.md](docs/API.md) | REST API reference |
| [DATABASE.md](docs/DATABASE.md) | Schema and PostGIS setup |
| [MODEL_CARD.md](docs/MODEL_CARD.md) | Honest ML documentation — what's trained, what isn't, and why |
| [ML_PIPELINE.md](docs/ML_PIPELINE.md) | Feature engineering and model training |
| [GEO_PIPELINE.md](docs/GEO_PIPELINE.md) | GEE integration and satellite processing |
| [RECOMMENDATION_ENGINE.md](docs/RECOMMENDATION_ENGINE.md) | Knowledge base and scoring |
| [SECURITY.md](docs/SECURITY.md) | Auth, roles, and security configuration |
| [DEPLOYMENT.md](docs/DEPLOYMENT.md) | Production deployment guide |

---

## Disclaimer

All predictions are AI-generated remote-sensing assessments. They should be verified through field inspection or consultation with a qualified agronomist before high-impact agricultural decisions are made. Stress driver attribution is always described as "possible," never "confirmed" — satellite imagery is indirect evidence of crop condition, not a substitute for it.
