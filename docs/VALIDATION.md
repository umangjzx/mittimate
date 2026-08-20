# Validation Strategy

## Core Principle

Never report accuracy on data the model was trained on. Never report accuracy on synthetic demo data.

---

## Satellite Data Validation

### Cloud Coverage
- Reject any observation with `cloud_percentage > MAX_CLOUD_PERCENTAGE` (default: 30%)
- Log rejection reason and count per field per period
- If insufficient valid observations remain: return `InsufficientDataError` with explanation

### Index Range Validation
- NDVI, NDWI, NDMI, NDRE: expected range [-1, 1]
- EVI: expected range approximately [-0.2, 0.8] for vegetation
- SAR VV/VH: expected range [-30, 0] dB
- Values outside expected range are flagged but not silently removed — they are stored with a data quality warning

### Minimum Observations
- Minimum 5 observations required before computing historical baseline (`MIN_OBSERVATIONS_FOR_BASELINE`)
- Minimum 3 observations required for temporal trend features
- Single-observation analysis is permitted but explicitly labeled as "low confidence"

---

## Model Validation (Phase 3)

### Data Split Strategy

**Field-level cross-validation:**
```
StratifiedGroupKFold(n_splits=5)
groups = field_id
```

This ensures no observations from the same field appear in both train and test sets.

### Holdout Sets

When sufficient data is available:
- **Regional holdout:** Hold out one geographic district entirely
- **Temporal holdout:** Train on earlier seasons, test on most recent season
- **Crop holdout:** Test generalization to a crop type not seen during training

### Required Metrics

| Metric | Required | Notes |
|--------|----------|-------|
| Macro F1 | Yes | Equal weight to all 4 stress classes |
| Per-class Precision | Yes | Identify which classes are confused |
| Per-class Recall | Yes | Identify which classes are missed |
| Confusion Matrix | Yes | Full class confusion analysis |
| False Positive Rate | Yes | Alert fatigue risk |
| False Negative Rate | Yes | Missed stress risk |

### What Must NOT Be Done

- Do not report training accuracy as model performance
- Do not use synthetic/demo data for training or evaluation
- Do not pixel-randomly split observations from the same field across train/test
- Do not claim accuracy improvement without running a comparative validation experiment

---

## Recommendation Engine Validation

### Expert Agreement
- Recommendations are based on documented agronomic literature
- Source and confidence are stored with each knowledge base entry
- Expert agronomist review of knowledge base entries before production use

### Coverage
- Track which crop types have knowledge base entries
- Flag gaps where no recommendations can be generated

### Outcome Correlation (Phase 4)
When multi-season outcome data is available:
- Compare recommended crops with farmer adoption and field outcome data
- Use this to re-rank or weight the scoring model
- Never train on fabricated outcome data

---

## Data Quality Monitoring

Tracked continuously:
- Fields with no satellite observations in last 30 days
- Observations with cloud_percentage > threshold
- Fields with no crop assignment
- Fields with no sowing date (affects growth stage calculation)
- Duplicate observations (same field + date + source)
- Geometry validation errors (invalid polygons, wrong CRS)

Reported in: `GET /system/data-quality`
