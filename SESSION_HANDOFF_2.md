# Session Handoff — 2026-08-20 (continues the 2026-08-19 handoff)

Paste this whole file to resume. Previous handoff (Phases 1–6, initial map/demo-mode fixes) is superseded by everything below — this session picked up from there and made a lot more real fixes.

## Environment — restart from scratch, every process is ephemeral

The previous session's Celery worker/beat got killed between sessions (background-process lifetime limit) and the whole stack needed a cold restart at least twice this session. **Assume everything is down and restart in this order:**

```bash
docker compose up -d postgres redis
```
Then via the Browser pane's `preview_start` tool (name: "backend", then name: "frontend" — configs already exist in `.claude/launch.json`).
Then two **separate** background Bash commands (Windows does not support Celery's embedded `-B` flag — `beat` must be its own process, not merged into the worker):
```bash
PYTHONPATH=backend backend/venv/Scripts/python.exe -m celery -A app.workers.celery_app worker --loglevel=info --pool=solo --queues=default,satellite,ml,reports
```
```bash
rm -f celerybeat-schedule celerybeat-schedule-shm celerybeat-schedule-wal
PYTHONPATH=backend backend/venv/Scripts/python.exe -m celery -A app.workers.celery_app beat --loglevel=info
```
Login: `demo@crophealth.platform` / `demo1234` (role ADMIN). The login page's email/password fields are supposed to be pre-filled via `useState` defaults but were observed empty in the live DOM more than once this session — don't assume they're filled, read the field values or just fill them explicitly before submitting.

**Gotchas learned the hard way this session:**
- If port 8000/3000 conflicts happen and `preview_start` refuses with "port in use by PID X (not a preview server)" — check `tasklist`/`Get-Process` for that PID first. It may be genuinely gone with only a stale netstat entry (harmless, just start anyway), or it may be the **user's own separate local process** competing for the port (happened this session — cost a lot of debugging time before the user said "i have stopped all local process now"). Ask if unsure rather than assuming it's a phantom.
- A browser tab that's been alive across many Fast-Refresh/HMR cycles can silently stop responding to clicks (confirmed twice: TopBar dropdown menu, login form submit both failed silently in an old tab, worked instantly in a fresh one). **If a UI interaction stops working for no visible reason, open a fresh tab before spending time debugging the stale one.**
- `docker exec crop_postgres psql -U cropuser -d crophealth -c "..."` is the fast path for verifying real DB state directly — used constantly this session to cross-check API claims against ground truth.
- **pandoc is not installed / not on PATH** in this environment (discovered this session, unresolved) — the `docx` skill's default "Read content" instruction (`pandoc -t markdown file.docx`) does not work here. Need to find an alternative (check for LibreOffice/`soffice`, or unzip the `.docx` and parse `word/document.xml` directly per the skill's "Editing" instructions, or another route) before the 3 pending reference documents (see below) can be read.

## Data state

**10 real fields now** (`is_demo=false` throughout), all created via the real pipeline against live GEE/Open-Meteo:

| Field | Crop | District | Health | Stress |
|---|---|---|---|---|
| Maize Block A | MAIZE | Nashik | 47.3 | Healthy |
| Sorghum Plot | SORGHUM | Solapur | 57.0 | Healthy |
| Cotton Field | COTTON | Nagpur | 36.1 | Healthy |
| Ahmednagar Wheat Field | WHEAT | Ahmednagar | 45.9 | Healthy |
| Bhandara Rice Field | RICE | Bhandara | 27.3 | Mild Stress (water) |
| Kolhapur Sugarcane Field | SUGARCANE | Kolhapur | 78.6 | Healthy |
| Dhule Groundnut Field | GROUNDNUT | Dhule | 35.3 | Healthy |
| Tiruppur Cotton Field | COTTON | Tiruppur (TN) | 33.2 | **NO_DATA** |
| Coimbatore Groundnut Field | GROUNDNUT | Coimbatore (TN) | 31.8 | **NO_DATA** |
| Coimbatore Maize Field | MAIZE | Coimbatore (TN) | 32.9 | **NO_DATA** |

The 3 Tamil Nadu fields' `NO_DATA` is **real, correct behavior, not a bug** — fully diagnosed this session (see below), do not "fix" it by fabricating a classification.

157 → **166 backend unit tests pass** (`backend/venv/Scripts/python.exe -m pytest backend/tests/unit/ -q`). Frontend `npx tsc --noEmit -p tsconfig.json` clean as of last check.

## Everything fixed/built this session (chronological)

1. **Map rendering** — `leaflet/dist/leaflet.css` was never imported anywhere (only custom color overrides existed), causing `overflow: visible` instead of `hidden` and tiles rendering outside the container. Fixed via `@import "leaflet/dist/leaflet.css";` in `globals.css`. Separately, Leaflet's tile fade-in is JS/rAF-driven, not CSS — if the tab is backgrounded/throttled during load the fade never completes and tiles stay at `opacity: 0` forever despite being fully loaded. Fixed with `fadeAnimation: false` on `L.map()` in `FieldMap.tsx` (and later `NewFieldPreviewMap.tsx`, `FieldDrawMap.tsx`).
2. **Demo Mode indicators** — `TopBar.tsx` pill and `DemoBanner.tsx` were hardcoded, always shown regardless of real `DEMO_MODE`. Added `services/systemService.ts` (`useSystemHealth`), wired both to it.
3. **`/stress` page 422 bug** — `page_size: 1000` exceeded the backend's `le=100` cap on every load, silently breaking the per-class count badges. Fixed to `page_size: 100`.
4. **TopBar notification dot** — hardcoded, always red regardless of actual unread count. Wired to the existing `useUnreadAlertCount()` hook (Sidebar already did this correctly — TopBar was the outlier).
5. **Admin pages built from scratch** — `/admin/users`, `/admin/sources`, `/admin/settings` were dead links (sidebar linked to them, no frontend routes or backend endpoints existed at all). Built real ones:
   - Backend: `users.py` endpoints (`GET/PATCH /users`, admin-only via existing `require_admin` dep), `UserService` with a **self-lockout guard** (admin can't deactivate/demote their own account), `/system/config` (explicit non-secret whitelist — never `settings.model_dump()`, which also holds `SECRET_KEY`/`DATABASE_URL`/API keys), `/system/pipeline-health` gated admin-only.
   - Frontend: Users table (inline role/status editing, no modal — none exists anywhere in this codebase), Data Sources (live GEE/DB/Redis status), Settings (read-only, explicit "env vars, restart required" banner — no fake save button).
   - Sidebar's ADMIN section now gated on `role === "ADMIN"` (was showing to every user regardless of role); TopBar's hardcoded `"Admin"` label replaced with the real logged-in user's name via new `useCurrentUser()`/`authService.ts`.
6. **Public registration lockdown** — `POST /auth/register` accepted any role including `ADMIN` with zero restriction. Now only `FARMER`/`VIEWER` self-registerable; added admin-only `POST /users` (via the new admin Users page) for elevated roles.
7. **ML honesty pass** — confirmed Layer A (rule-based z-score) is real and working; Layer B (Random Forest) has real code but no trained model, no real labeled data exists anywhere in the repo, and the training script explicitly refuses synthetic data (`ml/training/train_stress_model.py`'s own docstring). Searched hard for a legitimate public dataset (Kaggle candidate was almost certainly synthetic despite claiming "real-world" — classic dataset-farming pattern; AgriFieldNet/EuroCropsML are real but wrong target variable/region; ICRISAT is real but district-level 2015 data, wrong granularity; an MDPI India drought paper looked promising but data access unconfirmed) — concluded none are an honest fit. **Refused to fabricate training data even under direct pressure ("i want this to work")** — this is a considered position, not an oversight; don't revisit it without genuinely new real data.
   - **Hardened the training pipeline instead**: found and fixed a real bug — `StratifiedGroupKFold(n_splits=5)` hardcoded, but with fewer than 5 field groups (this project's actual count is small) it silently returns empty test folds, and `f1_score()` on an empty fold returns `NaN` with no error — meaning the one metric the script's docstring says must be trusted would have been silently garbage the first time anyone trained on this project's real data. Fixed by capping `n_splits` to the actual group count. Added 9 new tests (`backend/tests/unit/test_train_stress_model.py`) using clearly-synthetic `tmp_path` fixtures, including one that proves the saved model artifact is directly usable by the real inference path (`predict_stress_ml`) with zero glue code.
8. **Automated scheduling (Celery Beat)** — the `beat_schedule` config and `run_daily_pipeline` task already existed in code but had never actually been run. Found a real bug that would've crashed it immediately: `scheduled.py` dispatched with the literal string `job_id="scheduled"`, but the pipeline task does `UUID(job_id)` immediately — instant crash. Fixed by creating a real `ProcessingJob` row per field (same path a manual "Analyze" click uses). Discovered Windows doesn't support Celery's embedded `-B` beat flag — needed as its own process (see Environment section above). Temporarily set to hourly for observability, reverted to daily 2 AM UTC once confirmed working (verified via direct DB queries showing a real batch of 3 jobs completing with a shared `created_at` timestamp, no manual trigger).
9. **Added 7 new real fields** (see Data state table) across all 7 crops the recommendation engine supports, real locations, real GEE/weather pulls, real varied results (Bhandara Rice genuinely came back with detected water stress and a coherent explanation).
10. **Built the "Add Field" UI** — `/fields/new` was a dead link (button existed, no page). Built `NewFieldForm.tsx` + `NewFieldPreviewMap.tsx`, wired to the already-working `POST /fields` backend endpoint. Found and fixed a real bug along the way: `field_repo.py`'s `create()` computed `area_ha`/`centroid_lat`/`centroid_lon` correctly, then called `db.refresh()` **without flushing first**, silently discarding them — every field ever created (including the original 3) had null area/centroid. Fixed and backfilled all fields.
11. **GEE status false-negative bug** — the Data Sources page showed "Google Earth Engine: Unavailable" even though GEE genuinely worked the whole session (confirmed via `verify_gee.py` and the worker's many successful real GEE calls). Root cause: `is_gee_available()` just read a module-level flag (`_gee_available`) that's only ever set `True` **inside the Celery worker process** (which calls GEE init as part of every pipeline run) — the separate FastAPI backend process serving that dashboard page never calls GEE init itself, so its own copy of the flag never left `False`. Fixed `pipeline_health()` in `system.py` to do a live `initialize_gee()` call (idempotent, cheap) instead of reading a flag that was never true in that process. Verified in browser: now shows "Connected".
12. **Real polygon-drawing tool** — user flagged (correctly) that every field renders as a suspiciously perfect axis-aligned square, generated from a center point + side length (`squareFieldGeometry.ts`), not a real hand-traced boundary — "looks very fake." Built `FieldDrawMap.tsx` (click-to-place-vertex Leaflet map) + `drawnFieldGeometry()` helper, wired into `NewFieldForm.tsx` with a mode toggle ("Draw boundary" default vs "Auto-generate square" fallback). **TypeScript-checked clean but NOT yet click-tested live in the browser** — do that first before considering it done.

## Explicitly refused / flagged, not silently worked around

- **Layer B (Random Forest) training** — will not fabricate data. Real path forward needs either real field ground-truth labels (user confirmed: no access) or a legitimate public dataset (searched, none found). Training pipeline is hardened and ready the moment real data exists.
- **3 Tamil Nadu fields' `NO_DATA`** — diagnosed precisely: the classifier correctly finds the latest *non-null* NDVI, but the only one available is from **before these fields were even sown** (a historical Landsat pass predating the June 15 sowing date), so the baseline-period lookup correctly refuses to compare it against a mid-season baseline rather than silently comparing apples to oranges. Real, current Sentinel-1 SAR data exists for the correct time window, but Layer A's classifier has no pathway to use SAR/VH-VV at all — only NDVI/NDMI/NDRE (optical). Extending Layer A to use SAR as a fallback signal is a legitimate real improvement, **flagged for the user's sign-off, not implemented** — it's a remote-sensing methodology decision, not a quick patch.

## Immediate next task — IN PROGRESS, interrupted

User shared 4 reference documents for "how i want my project" (explicitly **not** a data source — just direction/methodology references):
- `D:\UPDATED_DOCS.pdf` — already read in full. An unrelated real MSc dissertation (Kavya Shree, Anna University, Nov 2025) on crop *type* classification (not stress) for Karnataka/AP/Telangana, done at Satyukt Analytics. Same core stack (GEE, Sentinel-1/2, Landsat, NDVI/GNDVI/EVI/SAVI, Random Forest via scikit-learn), real methodology, real reported metrics (86.25%/83.78% train/test accuracy) — but built on real proprietary Sat2Farm/APY data the user does **not** have access to. Useful as an architecture/methodology reference, not as trainable data.
- `D:\Proposal-2025-26 (1).docx`, `D:\Methodological Framework for Multi (1).docx`, `D:\Kavya sree (1).docx` — **not yet read**. Blocked on `pandoc` not being installed/found on this system (the `docx` skill's default read path). Next session: find an alternative way to read these (check for LibreOffice/`soffice` per the skill's other instructions, or unzip + parse `word/document.xml` directly) and report back what direction they describe for the project.

## Other open items (lower priority, not started)

- User asked for "both" on the square-boundary fix: real drawing tool (done, needs live browser verification) **and** a quick visual fix for the 10 *existing* fields' still-perfect-square boundaries (not started — would need either a new `PATCH /fields/{id}` geometry-update path, since `FieldUpdate` schema currently doesn't include geometry, or a one-time direct DB update script generating irregular organic-looking polygons in place of the squares).
- SIH readiness: covered thoroughly earlier this session — full engineering assessment given (real satellite pipeline, honest ML framing recommended for pitch, `docker-compose up` never tested end-to-end, no single "start everything" script, GEE rate/timing considerations for live demo pacing). Worth re-reading that assessment before demo day if it's coming up.
