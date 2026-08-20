# Recommendation Engine

## Design

A hybrid rule-based + scoring system that ranks intercrop companions by agronomic suitability.

## Stages

### Stage 1 — Hard Filters

Remove crops that are:
- Incompatible with the current season
- Incompatible with the soil type
- Excessively water-demanding when field is water-stressed (compatibility < 0.4)
- Unsuitable for the region (if regional constraints are specified)

### Stage 2 — Weighted Scoring

```
Score = 
  0.20 × root_complementarity
+ 0.20 × nitrogen_benefit
+ 0.15 × water_compatibility
+ 0.15 × canopy_compatibility
+ 0.10 × pest_benefit
+ 0.10 × soil_compatibility
+ 0.10 × stress_alignment_bonus
```

Weights are configurable in `configs/recommendation_weights.yaml`.

### Stage 3 — Context Adaptation

The `stress_alignment_bonus` adjusts based on current stress type:
- WATER_STRESS → prefer drought-tolerant companions (`drought_tolerance` score)
- NUTRIENT_STRESS → prefer nitrogen-fixers (`nitrogen_benefit` score)
- POSSIBLE_PEST_DISEASE → prefer pest-disrupting companions (`pest_benefit` score)

### Stage 4 — ML Ranker (Phase 4)

When outcome data is available (actual intercrop performance):
- Gradient Boosted Ranker or Learning-to-Rank
- Only trained on real outcome data — never on fabricated performance data

## Knowledge Base

Located in `recommendation/knowledge_base/agronomic_knowledge_base.py`.

Each entry has:
- Source reference (peer-reviewed / extension / expert / traditional)
- Confidence score (1.0 = peer-reviewed, 0.8 = extension, etc.)
- Knowledge base version
- Suitability constraints (season, soil, region, rainfall)

## Output Format

```
#1 Groundnut — 91/100

Why:
✓ Good nitrogen-fixation synergy
✓ Compatible root structure
✓ Suitable for current water-stress conditions

Expected Benefits:
Improved nutrient complementarity and resilience.

Confidence: 92%
```

## Disclaimer

All recommendations are based on documented agronomic compatibility and current field conditions.
Results should be verified with a local agronomist before implementation.
