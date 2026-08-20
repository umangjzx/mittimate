# Model Card — Stress Detection Model

## Model Overview

| Field | Value |
|-------|-------|
| Model Name | Crop Stress Classifier |
| Current Version | Rule-Based v1.0 (Phase 1) |
| Intended Use | Detect crop stress level from satellite-derived features |
| Input | Vegetation indices, SAR features, temporal features, environmental context |
| Output | Stress class + driver + confidence + explanation |
| Status | Rule-based (Phase 1, always runs) + distilled Random Forest (Phase 2, active) |

---

## Phase 1: Rule-Based Baseline

**Method:** z-score anomaly detection against field-level historical baseline.

**Thresholds (configurable):**
- HEALTHY: z > −1.0
- MILD_STRESS: −1.5 < z ≤ −1.0
- MODERATE_STRESS: −2.0 < z ≤ −1.5
- SEVERE_STRESS: z ≤ −2.0

**Performance:** Not yet measured on field-validated data. Phase 1 establishes the framework.

**Limitations:**
- z-score approach requires sufficient historical observations (minimum 5 recommended)
- Cannot distinguish all stress types from optical imagery alone
- Pest/disease attribution is tentative — requires field verification
- Performance varies by crop type, region, and growing season

---

## Phase 2: Distilled Random Forest Classifier (current)

**What this is:** trained on 650 real feature vectors from real historical
satellite/weather observations across the 10 real fields. The label for each
row is **not** independent ground truth — it is Layer A's own rule-based
classification (`predict_stress_rule_based`) applied to that same real
observation. This is knowledge distillation: teaching a Random Forest to
reproduce a validated rule engine in a smoother, learned form, not an
independently-validated stress classifier.

**Why this matters for interpreting results:** the model's ceiling is Layer
A's own logic. A high score here means "the Random Forest agrees with our
rules," not "the Random Forest is more accurate than our rules." No field
ground truth was used or invented.

**Training data:**
- 650 rows, 10 real fields, 22 of the originally-planned 83 features (SAR
  features present; several temporal/agronomic features not yet populated
  for all observations)
- Label distribution: 577 HEALTHY / 69 MILD / 3 MODERATE / 1 SEVERE — a
  single SEVERE example means that class is effectively unvalidated

**Cross-validated performance (StratifiedGroupKFold by field_id, n=5):**
- Macro F1 (agreement with Layer A on held-out fields): **0.74 ± 0.14**
- High variance is expected and disclosed here rather than hidden: only 10
  field-groups exist, so each fold's test set is a single field

**Driver attribution stays rule-based** — the model predicts stress class
only; cause (water/nutrient/pest) is still Layer A's domain-rule logic.

## Phase 3 Target: Independently-Validated Random Forest

The above becomes a genuine second opinion, not a smoothed copy of Layer A,
once trained on real field ground truth instead of distilled rule outputs.

**Planned features (83 total):**
- 14 vegetation/moisture indices (latest values)
- 28 temporal features (mean, std, slope, rolling stats per index)
- 8 z-score anomaly features
- 5 SAR features
- 6 environmental features
- 3 agronomic features (growth stage, days since sowing, crop type encoded)

**Validation strategy:**
- StratifiedGroupKFold by field_id (prevents data leakage)
- Region-level holdout set
- Season-level generalization test
- Report only cross-validated metrics

**Target metrics (to be measured, not assumed):**
- Primary: Macro F1 on 4-class prediction, against real field-verified labels
- Secondary: Precision/Recall per class, confusion matrix

---

## Known Limitations and Disclaimers

1. Satellite imagery provides indirect evidence of crop stress — it does not directly measure plant physiology.
2. Atmospheric effects, mixed pixels, and cloud shadows can affect index reliability.
3. The same spectral signal can arise from different causes (e.g., NDVI decline from both drought and disease).
4. Models trained in one region may not generalize to different crop systems, soils, or climates without validation.
5. Confidence scores represent model uncertainty — not probability of a field condition being present.
6. **This system should always be used as a decision-support tool, not as a replacement for field inspection or agronomist consultation.**

---

## Intended Use

- Screening large numbers of fields for potential stress
- Prioritizing field inspection resources
- Tracking stress trends over time
- Supporting agronomic decision-making

## Out-of-Scope Use

- Definitive disease diagnosis
- Legal compliance or insurance claims without field verification
- Replacing professional agronomic advice
- Yield prediction (separate model required)
