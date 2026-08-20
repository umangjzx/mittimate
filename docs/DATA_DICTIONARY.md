# Data Dictionary

## Satellite Indices

| Index | Full Name | Formula | Typical Range | What It Measures |
|-------|-----------|---------|---------------|-----------------|
| NDVI | Normalized Difference Vegetation Index | (NIR - Red) / (NIR + Red) | -1 to 1 (vegetation: 0.2–0.9) | General vegetation density and photosynthetic activity |
| GNDVI | Green NDVI | (NIR - Green) / (NIR + Green) | -1 to 1 | Chlorophyll content; more sensitive than NDVI in dense canopies |
| EVI | Enhanced Vegetation Index | 2.5 × (NIR - Red) / (NIR + 6×Red - 7.5×Blue + 1) | -1 to 1 | Vegetation; less saturated in dense cover; uses blue band |
| SAVI | Soil-Adjusted Vegetation Index | ((NIR - Red) / (NIR + Red + L)) × (1 + L) | -1 to 1.5 | Vegetation with soil brightness correction (L=0.5 default) |
| NDRE | Normalized Difference Red Edge | (NIR - RedEdge) / (NIR + RedEdge) | -1 to 1 | Canopy chlorophyll; sensitive to early nutrient stress |
| NDWI | Normalized Difference Water Index | (Green - NIR) / (Green + NIR) | -1 to 1 | Open surface water; positive = water body |
| NDMI | Normalized Difference Moisture Index | (NIR - SWIR) / (NIR + SWIR) | -1 to 1 | Canopy moisture / water content |
| VV | SAR VV Backscatter | Direct measurement (dB) | -25 to 0 dB | Surface roughness, soil moisture, structure |
| VH | SAR VH Backscatter | Direct measurement (dB) | -30 to -5 dB | Volume scattering, vegetation structure |
| VH/VV | SAR Polarization Ratio | VH - VV (dB domain) | Variable | Vegetation structure, canopy complexity |

## Stress Classes

| Class | NDVI z-score Range | Description |
|-------|--------------------|-------------|
| HEALTHY | z > -1.0 | Vegetation performing within or above historical baseline |
| MILD_STRESS | -1.5 < z ≤ -1.0 | Slightly below baseline; monitor closely |
| MODERATE_STRESS | -2.0 < z ≤ -1.5 | Notably below baseline; intervention may be needed |
| SEVERE_STRESS | z ≤ -2.0 | Significantly below baseline; urgent attention required |
| NO_DATA | N/A | Insufficient observations for classification |

Thresholds are configurable in `configs/recommendation_weights.yaml`.

## Stress Drivers

| Driver | Primary Satellite Indicators | Contextual Evidence |
|--------|------------------------------|---------------------|
| WATER_STRESS | NDMI decline, NDWI decline | Rainfall deficit, high temperature |
| NUTRIENT_STRESS | NDRE decline, GNDVI decline | Stable moisture, low soil nutrient data |
| POSSIBLE_PEST_DISEASE | Sudden NDVI drop, localized anomaly | Spatial pattern, abnormal temporal rate |
| POOR_ESTABLISHMENT | Low NDVI early in season | Early-season anomaly, sowing date context |
| GENERAL_VIGOR_DECLINE | Gradual NDVI decline | Multi-index decline without clear driver |
| UNKNOWN | Multiple conflicting signals | Low confidence |
| NONE | N/A | Used when stress_class = HEALTHY |

**Important:** Pest/disease attribution is always labeled "POSSIBLE" — satellite imagery cannot confirm disease diagnosis. Field inspection is required.

## Health Score

Scale: 0–100

| Score | Category | Interpretation |
|-------|----------|----------------|
| 80–100 | Excellent | Crop performing at or above expected levels |
| 65–79 | Good | Minor deviations from baseline; no action needed |
| 50–64 | Watch | Monitor closely; early signs of stress possible |
| 30–49 | At Risk | Clear stress signals; field inspection recommended |
| 0–29 | Critical | Severe stress; immediate attention required |

Components:
- NDVI absolute value (40% weight)
- NDVI z-score vs. baseline (35%)
- NDMI z-score (15%)
- Rainfall anomaly context (10%)

## Recommendation Scoring Dimensions

| Dimension | Description | Scale |
|-----------|-------------|-------|
| root_complementarity | Complementary root depths reduce soil competition | 0–1 |
| nitrogen_benefit | Nitrogen fixation or complementary nutrient cycling | 0–1 |
| water_compatibility | Compatible water requirements | 0–1 |
| canopy_compatibility | Light availability and canopy architecture | 0–1 |
| pest_benefit | Pest disruption or trap-crop benefits | 0–1 |
| soil_compatibility | Suitability to field's soil type | 0–1 |
| drought_tolerance | Resilience under water-limited conditions | 0–1 |

## Observation Source Labels

| Label | Meaning |
|-------|---------|
| SENTINEL2 | Sentinel-2 SR Harmonized (real GEE data) |
| SENTINEL1 | Sentinel-1 GRD (real GEE data) |
| LANDSAT8 | Landsat 8 Level-2 Collection 2 (real GEE data) |
| LANDSAT9 | Landsat 9 Level-2 Collection 2 (real GEE data) |
| DEMO | Synthetic deterministic demo data — NOT real imagery |

## Prediction Method Labels

| Label | Meaning |
|-------|---------|
| RULE_BASED | z-score anomaly detection against historical baseline |
| RANDOM_FOREST | Random Forest ML classifier (Phase 3) |
| GRADIENT_BOOST | XGBoost/LightGBM (Phase 3 advanced) |
| DEMO | Synthetic demo prediction |
| INSUFFICIENT_DATA | Not enough observations to classify |
