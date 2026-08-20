"""
Standalone Google Earth Engine credential check.

Run this after setting GEE_PROJECT_ID / GEE_SERVICE_ACCOUNT /
GEE_CREDENTIALS_PATH / GEE_USE_DEMO_MODE=false in .env, before running the
full pipeline — it gives a fast, isolated pass/fail instead of debugging
auth failures inside a Celery task.

Usage (from the backend/ directory, with the venv active):
    python scripts/verify_gee.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_PROJECT_ROOT = _BACKEND_DIR.parent
sys.path.insert(0, str(_BACKEND_DIR))    # for `app.*`
sys.path.insert(0, str(_PROJECT_ROOT))   # for `geospatial.*`, `ml.*`, `recommendation.*`

from app.core.config import settings
from geospatial.gee.client import GEENotConfiguredError, initialize_gee


def main() -> int:
    print("Checking GEE configuration...")
    print(f"  GEE_USE_DEMO_MODE   = {settings.GEE_USE_DEMO_MODE}")
    print(f"  GEE_PROJECT_ID      = {settings.GEE_PROJECT_ID or '(not set)'}")
    print(f"  GEE_SERVICE_ACCOUNT = {settings.GEE_SERVICE_ACCOUNT or '(not set)'}")
    print(f"  GEE_CREDENTIALS_PATH= {settings.GEE_CREDENTIALS_PATH or '(not set)'}")

    creds_path = Path(settings.GEE_CREDENTIALS_PATH or "gee_service_account.json")
    if not creds_path.is_absolute():
        # Resolve relative to the project root (one level up from backend/)
        creds_path = _PROJECT_ROOT / creds_path
    print(f"  Resolved key file   = {creds_path}")
    print(f"  Key file exists     = {creds_path.exists()}")
    print()

    if settings.GEE_USE_DEMO_MODE:
        print("ERROR: GEE_USE_DEMO_MODE is still true in .env. Set it to false to test real credentials.")
        return 1

    if not creds_path.exists():
        print(f"ERROR: Service account key file not found at {creds_path}")
        print("Download it from GCP Console → IAM & Admin → Service Accounts → your account → Keys.")
        return 1

    try:
        live = initialize_gee(
            project_id=settings.GEE_PROJECT_ID,
            service_account=settings.GEE_SERVICE_ACCOUNT,
            credentials_path=str(creds_path),
            demo_mode=False,
        )
    except GEENotConfiguredError as exc:
        print(f"FAILED: {exc}")
        return 1

    if not live:
        print("FAILED: initialize_gee() returned False unexpectedly.")
        return 1

    print("GEE authenticated successfully. Running a trivial query...")

    import ee

    try:
        # A tiny, cheap query — count Sentinel-2 images over a known point
        # for the last 30 days, to confirm both auth AND API access work.
        point = ee.Geometry.Point([73.7898, 19.9975])  # Nashik, Maharashtra
        collection = (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(point)
            .filterDate(ee.Date(ee.Date("2026-01-01")).advance(-60, "day"), "2026-01-01")
        )
        count = collection.size().getInfo()
        print(f"Query succeeded: found {count} Sentinel-2 images near Nashik in the sample window.")
        print("\nGEE is fully working. You can set GEE_USE_DEMO_MODE=false permanently and run real analyses.")
        return 0
    except Exception as exc:
        print(f"FAILED: authenticated, but the test query errored: {exc}")
        print(
            "This usually means the GCP project isn't registered for Earth Engine access yet, "
            "or the service account hasn't been added as a member on the Earth Engine project."
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
