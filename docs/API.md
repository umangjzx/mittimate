# API Reference

Base URL: `http://localhost:8000/api/v1`

Interactive docs: `http://localhost:8000/docs` (Swagger UI)

All endpoints require `Authorization: Bearer <access_token>` unless noted.

---

## Authentication

### POST /auth/register
Create a new user account.

**Body:**
```json
{
  "name": "Jane Farmer",
  "email": "jane@example.com",
  "phone": "+91-9876543210",
  "password": "securepassword",
  "role": "FARMER"
}
```

**Response:** `201 Created` — UserRead

---

### POST /auth/login
Authenticate and receive tokens.

**Body:**
```json
{ "email": "jane@example.com", "password": "securepassword" }
```

**Response:** `200 OK`
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

---

### POST /auth/refresh
Exchange a refresh token for a new access token.

---

### GET /auth/me
Returns the authenticated user's profile.

---

## Fields

### GET /fields
List all accessible fields (paginated, filterable).

**Query params:** `page`, `page_size`, `district`, `state`, `crop`, `stress_class`, `search`

**Response:** Paginated list of FieldSummary

---

### POST /fields
Create a new field with GeoJSON polygon geometry.

**Body:**
```json
{
  "farmer_id": "uuid",
  "field_name": "Block A",
  "geometry": {
    "type": "Polygon",
    "coordinates": [[[lon, lat], [lon, lat], [lon, lat], [lon, lat]]]
  },
  "crop": "MAIZE",
  "sowing_date": "2024-06-15",
  "season": "KHARIF",
  "district": "Nashik",
  "state": "Maharashtra",
  "soil_type": "loam"
}
```

**Response:** `201 Created` — FieldRead

---

### GET /fields/{id}
Full field detail including geometry.

---

### PATCH /fields/{id}
Update mutable field attributes (crop, season, notes, status).

---

### DELETE /fields/{id}
Delete a field. Requires FIELD_OFFICER or above.

---

### GET /fields/geojson
GeoJSON FeatureCollection of all accessible fields for map rendering.

**Query params:** `district`, `state`

---

### POST /fields/{id}/analyze
Trigger full satellite → ML → recommendation pipeline.

**Body:**
```json
{
  "start_date": "2024-06-01",
  "end_date": "2024-08-31",
  "force_reprocess": false
}
```

**Response:**
```json
{
  "job_id": "uuid",
  "status": "QUEUED",
  "message": "Analysis queued. Poll /api/v1/jobs/{job_id} for status."
}
```

---

### GET /fields/{id}/health
Latest health score, stress class, and explanation for a field.

**Response:**
```json
{
  "field_id": "uuid",
  "score": 58.3,
  "category": "WATCH",
  "stress_class": "MILD_STRESS",
  "stress_driver": "WATER_STRESS",
  "confidence": 0.72,
  "prediction_date": "2024-08-15",
  "explanation": {
    "stress_level": "MILD_STRESS",
    "likely_driver": "WATER_STRESS",
    "confidence_pct": 72,
    "main_evidence": [
      {
        "indicator": "NDVI z-score",
        "value": -1.3,
        "deviation": "1.3 standard deviations below historical mean",
        "interpretation": "Vegetation density slightly below baseline.",
        "weight": "PRIMARY"
      }
    ],
    "disclaimer": "..."
  }
}
```

---

### GET /fields/{id}/timeseries
Satellite index time series for chart rendering.

**Query params:** `days` (default: 90, max: 365)

---

### GET /fields/{id}/recommendations
Ranked intercropping recommendations.

---

### POST /fields/{id}/recommend
Trigger recommendation engine explicitly.

---

### GET /fields/{id}/report
Generate a field report.

**Query params:** `format` = `json` | `pdf` | `html` | `csv` | `geojson`

---

## Jobs

### GET /jobs/{job_id}
Poll a background job for status and progress.

**Response:**
```json
{
  "id": "uuid",
  "job_type": "FULL_PIPELINE",
  "status": "RUNNING",
  "progress_pct": 45,
  "current_step": "Calculating vegetation indices...",
  "created_at": "2024-08-15T10:30:00Z",
  "started_at": "2024-08-15T10:30:02Z"
}
```

**Status values:** `QUEUED` | `RUNNING` | `COMPLETED` | `FAILED` | `CANCELLED`

---

## Districts

### GET /districts/{district}/summary
KPI summary for a district.

### GET /districts/{district}/heatmap
GeoJSON point features for district stress heatmap.

### GET /districts/{district}/trends
Weekly stress trend data for chart rendering.

---

## System

### GET /system/health
Health check for all services (database, Redis, GEE).

### GET /system/models
List active ML model versions.

### GET /system/data-quality
System-wide data quality report.

---

## Error Responses

All errors follow this format:
```json
{
  "error": "ERROR_CODE",
  "message": "Human-readable message.",
  "details": {},
  "path": "/api/v1/..."
}
```

Common error codes:
| Code | HTTP | Meaning |
|------|------|---------|
| NOT_FOUND | 404 | Resource does not exist |
| AUTHENTICATION_FAILED | 401 | Invalid or missing token |
| AUTHORIZATION_FAILED | 403 | Insufficient role/permissions |
| VALIDATION_ERROR | 422 | Request body failed validation |
| SATELLITE_DATA_UNAVAILABLE | 503 | GEE or satellite API error |
| INSUFFICIENT_DATA | 422 | Not enough observations for analysis |
| MODEL_NOT_READY | 503 | ML model not loaded (demo mode active) |
