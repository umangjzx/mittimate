# Session Handoff — 2026-08-19

Paste this whole file (or point Claude Code at it) to resume work. Written because
the previous session's context filled up mid-task.

## Where things stand

Phases 1–6 of the original build roadmap are complete (backend, satellite pipeline,
stress engine, recommendation engine, dashboard, reports). This session's work was:
(1) getting the whole stack actually running locally, (2) switching it from demo mode
to **real** Google Earth Engine + Open-Meteo data, and (3) fixing everything that broke
along the way. Then a frontend bug report came in that is **not yet fixed** — see
"Immediate next task" below.

## Environment (already set up — do not redo)

- Python 3.13.15 venv at `backend/venv` (NOT the global Python — always invoke via
  `backend/venv/Scripts/python.exe`, never bare `python`)
- Postgres+PostGIS and Redis run via Docker: `docker compose up -d postgres redis`
  (ports 5433/6379). Backend/worker/frontend run **natively**, not in Docker —
  the Docker `backend`/`worker`/`frontend` services in `docker-compose.yml` were
  never tested end-to-end this session (Python 3.11 base image vs the 3.13 venv
  pins resolved here — may need its own fixing pass if you switch to full Docker).
- `.env` (project root) has **real** GEE credentials wired in:
  `GEE_PROJECT_ID=gee-sih-2026`, `GEE_SERVICE_ACCOUNT=sih-2026@gee-sih-2026.iam.gserviceaccount.com`,
  key file at `gee_service_account.json` (project root, gitignored — already there).
  `GEE_USE_DEMO_MODE=false`, `DEMO_MODE=false`, `WEATHER_PROVIDER=open_meteo` (free,
  no key needed, already verified working). `ML_USE_DEMO_PREDICTIONS=true` but no
  trained model file exists at `STRESS_MODEL_PATH` — this is fine and intentional,
  the rule-based Layer A stress detector is fully real and doesn't need a model.
- `backend/scripts/verify_gee.py` — standalone GEE credential check, run it first
  if satellite pulls ever start failing again.

## How to start everything

```bash
docker compose up -d postgres redis
backend/venv/Scripts/python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --app-dir backend
PYTHONPATH=backend backend/venv/Scripts/python.exe -m celery -A app.workers.celery_app worker --loglevel=info --pool=solo --queues=default,satellite,ml,reports
npm --prefix frontend run dev
```

Or the equivalent `make db-up`, `make run-backend`, `make workers-up`,
`make run-frontend` — the Makefile was broken (used bare `python`/`celery`/`pytest`
instead of the venv, and `cd backend && ...` which loses access to the root-level
`ml`/`geospatial`/`recommendation` packages) and was fixed this session.

Login: `demo@crophealth.platform` / `demo1234`

**Important gotcha**: `--app-dir backend` (not `cd backend`) for uvicorn, and
`PYTHONPATH=backend` from the project root (not `cd backend`) for celery — both
`app.*` (under `backend/`) and `ml.*`/`geospatial.*`/`recommendation.*` (at the repo
root) need to be importable simultaneously. Getting this wrong is why Celery failed
with `ModuleNotFoundError: No module named 'recommendation'` earlier this session.

## Data state

3 real fields, all `is_demo=false`, all successfully analyzed against live GEE/weather:

| Field | Crop | Observations | Health Score | Stress |
|---|---|---|---|---|
| Demo Field — Maize Block A | MAIZE | 67 | 47.3 | HEALTHY |
| Demo Field — Sorghum Plot | SORGHUM | 83 | 57.0 | HEALTHY |
| Demo Field — Cotton Field | COTTON | 74 | 36.1 | HEALTHY |

(Field *names* still say "Demo Field —" as a cosmetic leftover from seeding — not
functionally a problem, is_demo flag is what matters, but could rename via the
edit-field UI if desired.)

Real Sentinel-2 imagery for these coordinates is currently sparse (monsoon cloud
cover in Maharashtra in August) — the pipeline correctly falls back to Sentinel-1
(SAR, unaffected by clouds) and historical Landsat. This is real data behaving
correctly, not a bug.

## Every bug found + fixed this session (for context on what's already solid)

1. `GET /fields/{id}` and create/update 500'd — raw PostGIS `WKBElement` passed
   straight into `FieldRead.model_validate()`. Fixed with an explicit `_field_to_read()`
   constructor in `backend/app/services/field_service.py`.
2. **Celery pipeline never committed its DB writes** — every "successful" run was
   silently rolled back. Fixed in `pipeline.py`, `recommendation.py` (added `db.commit()`
   on success, `db.rollback()` + separate commit of FAILED status on error).
3. JobPoller froze at "QUEUED" forever — `useJobStatus`'s `refetchInterval` used the
   TanStack Query v4 callback signature `(data) => ...`; v5 passes the `query` object.
   Fixed in `frontend/services/fieldService.ts`.
4. Recommendations never refreshed after analysis completed — `handleJobSettled` in
   `FieldHealthHeader.tsx` invalidated `field-health`/`timeseries` but not
   `recommendations`/`stress-timeline`. Fixed.
5. Field list filters (search/district/crop/stress) were entirely decorative — no
   state or onChange handlers at all. Wired up in `FieldFilters.tsx` +
   `FieldsPageClient.tsx` (new) + backend `field_service.py` stress_class filtering.
6. `Unconsumed column names: quality_flags` crashed every real pipeline run —
   `cloud_filter.py` tags a bookkeeping key that isn't a real DB column. Fixed by
   filtering to valid columns in `satellite_repo.py::bulk_upsert_observations`.
7. **"Latest prediction/observation" queries had no tie-breaker** on date — when two
   rows shared a date (e.g. old demo row + new real row), results were arbitrary/stale.
   Fixed with `created_at` tie-breaks everywhere, including converting two
   max-date-subquery-joins to proper `ROW_NUMBER()` window queries, in:
   `health_service.py`, `report_service.py`, `recommendation/rules/engine.py`,
   `prediction_repo.py`, `satellite_repo.py`.
8. Real pipeline re-did an expensive ~4-minute 5-year Landsat historical backfill on
   **every** re-analysis, not just the first, whenever recent Sentinel-2 stayed sparse.
   Fixed with an `existing_landsat_count` check in `_real_pipeline.py` — cut re-analysis
   from 216s to 20s.
9. Recommendations inherited `is_demo` from the *field's* stored flag instead of the
   *run's* actual provenance — real analyses on a demo-seeded field got mislabeled as
   demo. Fixed by adding an explicit `is_demo` param to `RecommendationEngine.run()`,
   passed by each pipeline (`_real_pipeline.py` → `False`, `_demo_pipeline.py` → `True`).
10. **Only the first Celery task per worker process lifetime succeeded** — every task
    after that crashed with `Task ... got Future ... attached to a different loop`.
    Classic SQLAlchemy-async-engine-across-multiple-`asyncio.run()`-calls bug: the
    connection pool binds to the loop of its first use; `asyncio.run()` makes a new
    loop per task. Fixed by disposing the engine's pool at the end of every task
    (`pipeline.py`, `recommendation.py`, `scheduled.py`) so the next task gets a fresh
    pool. This was silently capping the whole system at "one real analysis, ever,
    per worker restart" before the fix.
11. `next.config.ts` isn't supported by the installed Next.js 14.2.3 (TS config support
    is a Next 15 feature) — the frontend literally could not start. Converted to
    `next.config.mjs`.
12. `passlib` 1.7.4 (unmaintained) breaks against `bcrypt` ≥4.1's new API. Pinned
    `bcrypt==4.0.1` in `backend/requirements.txt`.
13. The whole `Makefile` was broken for this project's actual structure (see "How to
    start everything" above) — fixed `run-backend`, `workers-up`, `run-frontend`,
    `db-migrate`, `db-rollback`, `db-seed-demo`, `test-backend`, `lint-backend`,
    `install-backend`.
14. `docker-compose.yml`'s `backend`/`worker`/`beat` services only mounted `./backend`,
    never the root-level `ml`/`geospatial`/`recommendation` packages — would hit the
    same `ModuleNotFoundError` as bug #10-adjacent-issue if run in Docker. Added the
    three missing volume mounts. **Not yet tested end-to-end in Docker.**

## Immediate next task — NOT YET DONE

User reported (with a screenshot from their own browser, localhost:3000):
**"the maps in frontend are not rendering properly and also check all like this"**

### A. Map sizing bug — fix applied, NOT YET VERIFIED IN BROWSER

`frontend/components/map/FieldMap.tsx` is the single shared Leaflet map component
used by `/maps`, `/stress`, and the Overview dashboard's `RegionalHealthMap.tsx`.
Screenshot showed the map rendering as a small ~320×170px tile block in the corner
of a much larger dark container — classic Leaflet bug: it reads the container's
size once at `L.map()` construction time, and if the container hasn't reached its
final CSS-computed size yet (grid/flex layout settling, Suspense, dynamic import
timing), the map renders small and stays that way.

**Fix already applied** (uncommitted-to-memory, but written to disk) in
`FieldMap.tsx`: added `map.invalidateSize()` immediately + on next
`requestAnimationFrame`, plus a `ResizeObserver` on the container that keeps calling
`invalidateSize()` for the life of the component. A `resizeObserverRef` was added
and properly cleaned up in the effect's return function.

**TODO**: restart/reload the frontend dev server, navigate to `/`, `/maps`, `/stress`
in a browser and visually confirm the map now fills its container correctly on all
three pages. Run `npx tsc --noEmit -p frontend/tsconfig.json` first to make sure the
`ResizeObserver` typing didn't break anything.

### B. Hardcoded "Demo Mode" UI indicators — FOUND, NOT YET FIXED

Two places show a "Demo Mode" indicator that is **hardcoded and never reads real
backend state**, so they kept showing even after `DEMO_MODE=false` was set:

1. `frontend/components/layout/TopBar.tsx` (~line 24-28): the "Demo Mode" pill next
   to the notification bell is unconditional static JSX — always renders regardless
   of anything.
2. `frontend/components/ui/DemoBanner.tsx`: the "Demo Mode Active — All satellite
   data..." banner. Was mid-way through checking where this is *used* (which
   page/layout renders `<DemoBanner />`) when the session ended — need to
   `grep -rn "<DemoBanner" frontend/app frontend/features` to find every usage site
   and confirm whether any of them already gate it on something (unlikely, given the
   component itself has no props) or if it's also just unconditionally shown.

**Fix plan** (not started):
1. Backend already exposes the real flag: `GET /api/v1/system/health` returns
   `{"demo_mode": settings.DEMO_MODE, ...}` (see `backend/app/api/v1/endpoints/system.py`).
2. Add a small React Query hook — e.g. `useSystemHealth()` in a new or existing
   service file — that fetches `/system/health` and exposes `demo_mode`.
3. Wire `TopBar.tsx`'s pill to only render `demo_mode === true`.
4. Wire `DemoBanner.tsx` similarly (accept a prop, or fetch internally — whichever
   matches how it's actually invoked once you find the call sites).
5. Verify in browser: with `DEMO_MODE=false`, neither the pill nor the banner should
   appear anywhere in the app anymore.

Note: this is a **different, correct** demo indicator that should be left alone —
`FieldHealthHeader.tsx`'s per-field "Demo" badge, which reads `field.is_demo` for
that specific field. That one was verified working correctly earlier this session
(shows only on genuinely demo-flagged fields, and all 3 seeded fields now have
`is_demo=false` so it correctly doesn't show for them).

### C. "check all like this" — broader audit not yet done

The user asked to check for *other* instances of this same class of bug (hardcoded
UI state that should reflect real backend data). Not yet audited:
- `frontend/features/analytics/OverviewMetrics.tsx`, `StressTrendsChart.tsx`,
  `TopRiskFields.tsx` — these predate this session's work and haven't been reviewed
  for hardcoded values or the same Leaflet-style sizing issue.
- Grep the whole frontend for other suspicious always-true conditionals or static
  "Demo"/mock-looking JSX: `grep -rn "Demo Mode\|is_demo\|mock\|placeholder" frontend/components frontend/features` as a starting point.
- Any other Leaflet/chart component that might share FieldMap's sizing bug pattern
  (Recharts components are generally fine since `ResponsiveContainer` handles this
  correctly, but worth a quick visual pass).

## Engineering rules to keep following

1. Never fabricate satellite data, ML metrics, or agronomic facts.
2. All demo data rows carry `is_demo=True` — never mix with production (this bit us
   hard this session — see bug #9 and the cleanup steps taken on all 3 fields).
3. Every prediction stores `model_version`, `feature_version`, `prediction_method`.
4. After any backend change: `backend/venv/Scripts/python.exe -m pytest backend/tests/unit/ -q`
   (157 tests, all passing as of end of session — keep it that way).
5. After any frontend change: `cd frontend && npx tsc --noEmit -p tsconfig.json`
   (zero errors as of end of session).
6. Prefer fixing root causes over workarounds — this session's biggest wins (bugs
   #2, #7, #10) were all "the bug only shows up when you actually run it," found by
   testing against the real running app rather than just reading code.
