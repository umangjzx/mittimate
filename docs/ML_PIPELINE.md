# ML Pipeline

## Prediction Strategy

The stress detection system runs two layers simultaneously.

### Layer A — Rule-based anomaly detection (always active)

Uses z-score comparison against historical baselines.

```
z = (current_value - historical_mean) / historical_std

HEALTHY:          z > -1.0
MILD_STRESS:      -1.5 < z <= -1.0
MODERATE_STRESS:  -2.0 < z <= -1.5
SEVERE_STRESS:    z <= -2.0
```

These thresholds are configurable in `configs/recommendation_weights.yaml`.

**This layer does not require a trained ML model.** It provides reliable stress detection from day one using any adequate observation history.

### Layer B — ML classifier (requires labeled training data)

Phase 3 implements a Random Forest classifier.

Input features:
- Vegetation indices: NDVI, GNDVI, EVI, SAVI, NDRE, NDWI, NDMI
- SAR: VV, VH, VH/VV ratio
- Temporal: NDVI slope, consecutive declines, rolling mean/std
- Anomaly: z-scores for NDVI, NDMI, NDRE
- Environmental: rainfall anomaly, temperature anomaly
- Agronomic: days since sowing, growth stage, crop type

## Training Requirements

**DO NOT train on synthetic/demo data.**

Required labeled dataset format:
```csv
field_id,observation_date,ndvi_mean,ndvi_std,...,stress_class
```

`stress_class` must be ground-truth labeled by field observations or expert annotation.

Training script: `ml/training/train_stress_model.py`

## Validation Strategy

- Field-level cross-validation (StratifiedGroupKFold on field_id)
- This prevents data leakage from same-field observations across train/test
- Report only cross-validated metrics, never training-set accuracy
- Prefer region-level and season-level validation to test generalization

## Model Versioning

Every prediction stores:
- `model_version` (e.g., "RF-Stress-v1.2")
- `feature_version` (e.g., "FeatureSet-v1.4")
- `prediction_method` (RULE_BASED | RANDOM_FOREST | DEMO)

All model artifacts are stored in `models/artifacts/` (gitignored).
Version metadata is stored in the `model_versions` database table.

## Explainability

Rule-based predictions: structured evidence points (indicator, value, interpretation, weight)
ML predictions: SHAP values for feature importance (Phase 3)

See `ml/explainability/shap_explainer.py`.
