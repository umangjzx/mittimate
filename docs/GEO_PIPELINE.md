# Geospatial Pipeline

## GEE Setup (Phase 2)

1. Create a Google Earth Engine project at https://earthengine.google.com/
2. Create a Service Account in Google Cloud Console
3. Download the JSON key — **NEVER commit this file**
4. Set in `.env`:
   ```
   GEE_PROJECT_ID=your-project-id
   GEE_SERVICE_ACCOUNT=your-sa@your-project.iam.gserviceaccount.com
   GEE_CREDENTIALS_PATH=gee_service_account.json
   GEE_USE_DEMO_MODE=false
   ```

## Satellite Collections

| Source | Collection ID | Bands Used |
|--------|--------------|------------|
| Sentinel-2 SR | COPERNICUS/S2_SR_HARMONIZED | B2, B3, B4, B8, B8A, B11, QA60 |
| Sentinel-1 GRD | COPERNICUS/S1_GRD | VV, VH |
| Landsat 8 | LANDSAT/LC08/C02/T1_L2 | SR_B2-7 |
| Landsat 9 | LANDSAT/LC09/C02/T1_L2 | SR_B2-7 |

## Cloud Masking

Sentinel-2: QA60 bitmask (cloud and cirrus bits)
Landsat: pixel_qa band cloud mask

Any observation with cloud_percentage > MAX_CLOUD_PERCENTAGE (default: 30%) is excluded.

## Index Computation

All indices computed in `ml/features/vegetation_indices.py`.
GEE can compute these server-side for efficiency; results are reduced to field-level means.

## Graceful Degradation

If GEE is unavailable:
- SatelliteDataError is raised with an actionable message
- Processing job is marked FAILED with explanation
- Demo mode fallback is used if DEMO_MODE=true
- One failed field does not affect other fields in the same job batch
