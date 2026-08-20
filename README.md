# Crop Health Platform

AI-based Crop Health Monitoring & Intelligent Intercropping Recommendation System.

> Satellite-powered agricultural intelligence for farmers, field officers, agronomists, and agricultural organizations.

---

## What It Does

This platform answers two core questions for every monitored field:

1. **"How healthy is this crop?"**  
   Multi-temporal Sentinel-2, Sentinel-1, and Landsat analysis detects water stress, nutrient stress, possible pest/disease pressure, and general vigor decline — with confidence scores, explanations, and historical comparison.

2. **"What should the farmer do about it?"**  
   A hybrid rule-based + ML recommendation engine suggests ranked companion/intercrop crops with full agronomic rationale based on current stress, soil type, season, region, and crop compatibility.

---

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Node.js 20+
- Python 3.11+

### 1. Clone and configure

```bash
git clone <repo>
cd crop-health-platform
cp .env.example .env
# Edit .env — at minimum set a strong SECRET_KEY
# Leave DEMO_MODE=true for development
```

### 2. Start all services

```bash
docker-compose up -d postgres redis
make db-migrate
make db-seed-demo   # optional: load demo fields
make run-backend    # FastAPI at http://localhost:8000
make run-frontend   # Next.js at http://localhost:3000
```

### 3. Access

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| Celery Monitor | http://localhost:5555 |

---

## Demo Mode

When `DEMO_MODE=true` (default), the platform uses synthetic but deterministic satellite data.  
All demo data is labeled with `is_demo: true` and a yellow "Demo Mode" banner is shown.

**Demo data is NEVER mixed with production data.**

To use real satellite data:
1. Set `DEMO_MODE=false` and `GEE_USE_DEMO_MODE=false`
2. Configure `GEE_PROJECT_ID`, `GEE_SERVICE_ACCOUNT`, `GEE_CREDENTIALS_PATH`
3. See `docs/GEO_PIPELINE.md` for full GEE setup

---

## Architecture

See [ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full system design.

```
Frontend (Next.js + TypeScript + Leaflet)
         ↕
Backend API (FastAPI + PostgreSQL/PostGIS + Redis)
         ↕
Background Workers (Celery)
         ↕
Satellite Pipeline → ML Engine → Recommendation Engine
```

---

## Development Phases

| Phase | Focus | Status |
|-------|-------|--------|
| 1 | Foundation — auth, fields, DB, map, demo pipeline | ✅ Complete |
| 2 | Satellite pipeline — GEE, Sentinel-2, Sentinel-1, Landsat | ✅ Complete |
| 3 | Stress engine — baseline, anomaly detection, RF classifier | ✅ Complete |
| 4 | Recommendation engine — knowledge base, rules, ML ranking | ✅ Complete |
| 5 | Dashboard — field page, district analytics, alerts, stress map | ✅ Complete |
| 6 | Reports — PDF (ReportLab), HTML (Jinja2), GeoJSON, CSV + all API endpoints | ✅ Complete |
| 7 | Validation & MLOps | ⏳ |

---

## Project Structure

```
crop-health-platform/
├── backend/         FastAPI app, models, services, workers
├── frontend/        Next.js dashboard
├── ml/              Feature engineering, training, inference, explainability
├── geospatial/      GEE client, indices, preprocessing
├── recommendation/  Knowledge base, rules engine, ranking
├── data/            Raw, processed, demo data (gitignored)
├── models/          Model artifacts (gitignored)
├── configs/         Scoring weights, thresholds
├── docker/          Dockerfiles
└── docs/            Architecture, API, ML pipeline docs
```

---

## Important Engineering Notes

- Never hard-code satellite data or fabricate ML metrics
- All predictions include confidence, model version, and explanation
- Demo mode is clearly labeled everywhere — never mixed with production
- Rule-based stress detection is always active (no model required)
- ML model training requires real labeled field data — see `ML_PIPELINE.md`
- Every recommendation includes full agronomic rationale and source references

---

## Documentation

| Document | Description |
|----------|-------------|
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design and data flows |
| [API.md](docs/API.md) | REST API reference |
| [DATABASE.md](docs/DATABASE.md) | Schema and PostGIS setup |
| [ML_PIPELINE.md](docs/ML_PIPELINE.md) | Feature engineering and model training |
| [GEO_PIPELINE.md](docs/GEO_PIPELINE.md) | GEE integration and satellite processing |
| [RECOMMENDATION_ENGINE.md](docs/RECOMMENDATION_ENGINE.md) | Knowledge base and scoring |
| [SECURITY.md](docs/SECURITY.md) | Auth, roles, and security configuration |
| [DEPLOYMENT.md](docs/DEPLOYMENT.md) | Production deployment guide |

---

## Disclaimer

All predictions are AI-generated remote-sensing assessments. They should be verified through field inspection or consultation with a qualified agronomist before high-impact agricultural decisions are made. The system clearly labels predictions with confidence scores and explanatory evidence, and uses the phrase "possible" rather than "confirmed" for stress driver attribution.
