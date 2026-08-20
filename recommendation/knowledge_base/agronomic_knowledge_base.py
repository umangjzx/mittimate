"""
Agronomic knowledge base — structured crop compatibility data.

Sources are documented for each entry.
Confidence scores reflect evidence quality:
  1.0 = peer-reviewed literature
  0.8 = extension service documentation
  0.6 = expert agronomist input
  0.4 = traditional/farmer knowledge

All entries are versioned and can be updated independently.
"""
from __future__ import annotations

from typing import List


KNOWLEDGE_BASE_VERSION = "1.0.0"

# ============================================================
# Knowledge base entries
# Format: dict with all compatibility dimensions
# ============================================================

CROP_PAIRS: List[dict] = [

    # ---- Maize + Groundnut ----
    {
        "current_crop": "MAIZE",
        "companion_crop": "GROUNDNUT",
        "water_compatibility": 0.75,
        "nitrogen_benefit": 0.90,
        "root_complementarity": 0.85,
        "canopy_compatibility": 0.82,
        "pest_benefit": 0.70,
        "soil_compatibility": 0.80,
        "drought_tolerance": 0.72,
        "light_compatibility": 0.78,
        "overall_score": 0.82,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["loam", "sandy_loam", "clay_loam"],
        "suitable_regions": None,  # None = all regions
        "min_rainfall_mm": 400,
        "max_rainfall_mm": 1200,
        "agronomic_notes": (
            "Classic cereal-legume intercrop. Groundnut fixes atmospheric nitrogen "
            "benefiting maize. Complementary root depths reduce competition. "
            "Canopy architecture allows light penetration to groundnut. "
            "Under water stress, groundnut's drought tolerance provides resilience."
        ),
        "source_reference": "ICRISAT Intercropping Research Bulletin; Rao & Willey (1980)",
        "source_type": "peer_reviewed",
        "confidence": 0.92,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Maize + Cowpea ----
    {
        "current_crop": "MAIZE",
        "companion_crop": "COWPEA",
        "water_compatibility": 0.80,
        "nitrogen_benefit": 0.85,
        "root_complementarity": 0.78,
        "canopy_compatibility": 0.75,
        "pest_benefit": 0.68,
        "soil_compatibility": 0.85,
        "drought_tolerance": 0.80,
        "light_compatibility": 0.72,
        "overall_score": 0.78,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["loam", "sandy_loam"],
        "suitable_regions": None,
        "min_rainfall_mm": 300,
        "max_rainfall_mm": 1000,
        "agronomic_notes": (
            "Cowpea is a heat and drought-tolerant legume that fixes nitrogen. "
            "Effective under moderate water stress conditions."
        ),
        "source_reference": "FAO Intercropping Guidelines; Singh (1983)",
        "source_type": "peer_reviewed",
        "confidence": 0.85,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Sorghum + Groundnut ----
    {
        "current_crop": "SORGHUM",
        "companion_crop": "GROUNDNUT",
        "water_compatibility": 0.85,
        "nitrogen_benefit": 0.88,
        "root_complementarity": 0.80,
        "canopy_compatibility": 0.76,
        "pest_benefit": 0.65,
        "soil_compatibility": 0.82,
        "drought_tolerance": 0.88,
        "light_compatibility": 0.74,
        "overall_score": 0.80,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["loam", "sandy_loam", "red_soil"],
        "suitable_regions": ["dryland"],
        "min_rainfall_mm": 300,
        "max_rainfall_mm": 900,
        "agronomic_notes": (
            "Highly suitable for dryland farming under water stress. "
            "Both crops are drought tolerant. Nitrogen benefit from groundnut "
            "helps sorghum performance in nutrient-limited soils."
        ),
        "source_reference": "ICRISAT Dryland Farming Research; Willey et al. (1983)",
        "source_type": "peer_reviewed",
        "confidence": 0.88,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Cotton + Groundnut ----
    {
        "current_crop": "COTTON",
        "companion_crop": "GROUNDNUT",
        "water_compatibility": 0.65,
        "nitrogen_benefit": 0.80,
        "root_complementarity": 0.70,
        "canopy_compatibility": 0.60,
        "pest_benefit": 0.75,
        "soil_compatibility": 0.72,
        "drought_tolerance": 0.65,
        "light_compatibility": 0.65,
        "overall_score": 0.70,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["black_cotton_soil", "loam"],
        "suitable_regions": None,
        "min_rainfall_mm": 500,
        "max_rainfall_mm": 1200,
        "agronomic_notes": (
            "Common in Indian dryland systems. Groundnut uses light gaps in cotton. "
            "Note: canopy management important to prevent light competition at cotton maturity."
        ),
        "source_reference": "CICR Technical Bulletin; ICAR Extension Notes",
        "source_type": "extension",
        "confidence": 0.75,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Wheat + Mustard ----
    {
        "current_crop": "WHEAT",
        "companion_crop": "MUSTARD",
        "water_compatibility": 0.72,
        "nitrogen_benefit": 0.45,
        "root_complementarity": 0.68,
        "canopy_compatibility": 0.65,
        "pest_benefit": 0.55,
        "soil_compatibility": 0.78,
        "drought_tolerance": 0.60,
        "light_compatibility": 0.70,
        "overall_score": 0.65,
        "suitable_seasons": ["RABI"],
        "suitable_soil_types": ["loam", "alluvial"],
        "suitable_regions": None,
        "min_rainfall_mm": 200,
        "max_rainfall_mm": 700,
        "agronomic_notes": (
            "Traditional Rabi intercrop in Indo-Gangetic plains. "
            "Mustard matures faster than wheat and uses early-season light. "
            "Some evidence of improved land equivalent ratio."
        ),
        "source_reference": "IARI Research Bulletins; PAU Recommendations",
        "source_type": "extension",
        "confidence": 0.78,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Rice + Azolla ----
    {
        "current_crop": "RICE",
        "companion_crop": "AZOLLA",
        "water_compatibility": 0.95,
        "nitrogen_benefit": 0.88,
        "root_complementarity": 0.90,
        "canopy_compatibility": 0.85,
        "pest_benefit": 0.50,
        "soil_compatibility": 0.90,
        "drought_tolerance": 0.30,
        "light_compatibility": 0.88,
        "overall_score": 0.79,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["alluvial", "clay", "paddy"],
        "suitable_regions": ["irrigated", "flooded"],
        "min_rainfall_mm": 1000,
        "max_rainfall_mm": 3000,
        "agronomic_notes": (
            "Azolla is a water fern with nitrogen-fixing cyanobacterial symbiont. "
            "Grows on water surface in paddy fields and provides organic nitrogen. "
            "Not suitable under water stress — requires flooded or saturated conditions."
        ),
        "source_reference": "IRRI Technical Bulletin; Watanabe et al. (1977)",
        "source_type": "peer_reviewed",
        "confidence": 0.85,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Sugarcane + Onion ----
    {
        "current_crop": "SUGARCANE",
        "companion_crop": "ONION",
        "water_compatibility": 0.68,
        "nitrogen_benefit": 0.30,
        "root_complementarity": 0.82,
        "canopy_compatibility": 0.80,
        "pest_benefit": 0.60,
        "soil_compatibility": 0.72,
        "drought_tolerance": 0.55,
        "light_compatibility": 0.78,
        "overall_score": 0.65,
        "suitable_seasons": ["RABI", "ANNUAL"],
        "suitable_soil_types": ["loam", "clay_loam"],
        "suitable_regions": None,
        "min_rainfall_mm": 500,
        "max_rainfall_mm": 1500,
        "agronomic_notes": (
            "Onion uses inter-row space in early sugarcane growth. "
            "Shallow root system complements deep sugarcane roots. "
            "Provides an early income before sugarcane matures."
        ),
        "source_reference": "IISR Technical Recommendations; Maharashtra Agriculture Dept",
        "source_type": "extension",
        "confidence": 0.72,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Rice + Sesbania ----
    {
        "current_crop": "RICE",
        "companion_crop": "SESBANIA",
        "water_compatibility": 0.90,
        "nitrogen_benefit": 0.92,
        "root_complementarity": 0.80,
        "canopy_compatibility": 0.70,
        "pest_benefit": 0.55,
        "soil_compatibility": 0.85,
        "drought_tolerance": 0.35,
        "light_compatibility": 0.75,
        "overall_score": 0.78,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["alluvial", "clay", "paddy"],
        "suitable_regions": ["irrigated", "flooded"],
        "min_rainfall_mm": 900,
        "max_rainfall_mm": 2800,
        "agronomic_notes": (
            "Sesbania is a fast-growing green-manure legume commonly relay-cropped "
            "or intercropped with rice, then incorporated into the soil to fix "
            "nitrogen before or during the main crop cycle. Not drought tolerant — "
            "requires the same standing water rice does, so offers little resilience "
            "under water stress."
        ),
        "source_reference": "IRRI Green Manure Technical Bulletin; Meelu & Morris (1988)",
        "source_type": "peer_reviewed",
        "confidence": 0.82,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Wheat + Chickpea ----
    {
        "current_crop": "WHEAT",
        "companion_crop": "CHICKPEA",
        "water_compatibility": 0.78,
        "nitrogen_benefit": 0.80,
        "root_complementarity": 0.72,
        "canopy_compatibility": 0.68,
        "pest_benefit": 0.60,
        "soil_compatibility": 0.75,
        "drought_tolerance": 0.75,
        "light_compatibility": 0.70,
        "overall_score": 0.74,
        "suitable_seasons": ["RABI"],
        "suitable_soil_types": ["loam", "alluvial", "clay_loam"],
        "suitable_regions": None,
        "min_rainfall_mm": 250,
        "max_rainfall_mm": 650,
        "agronomic_notes": (
            "Chickpea is a deep-rooted, drought-tolerant Rabi legume that fixes "
            "nitrogen and offers a resilience margin under below-average rainfall. "
            "Row intercropping reduces both crops' vulnerability to single-crop "
            "price/yield failure."
        ),
        "source_reference": "ICAR-IIPR Chickpea Intercropping Recommendations",
        "source_type": "extension",
        "confidence": 0.75,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Cotton + Cowpea ----
    {
        "current_crop": "COTTON",
        "companion_crop": "COWPEA",
        "water_compatibility": 0.78,
        "nitrogen_benefit": 0.82,
        "root_complementarity": 0.75,
        "canopy_compatibility": 0.70,
        "pest_benefit": 0.72,
        "soil_compatibility": 0.78,
        "drought_tolerance": 0.78,
        "light_compatibility": 0.68,
        "overall_score": 0.75,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["black_cotton_soil", "loam", "sandy_loam"],
        "suitable_regions": None,
        "min_rainfall_mm": 350,
        "max_rainfall_mm": 1000,
        "agronomic_notes": (
            "Cowpea's rapid ground cover suppresses early-season weeds around cotton "
            "and fixes nitrogen in a crop system that is otherwise nitrogen-hungry. "
            "Drought-tolerant, so it holds up reasonably well if the season turns dry."
        ),
        "source_reference": "CICR Technical Bulletin on Cotton-Based Intercropping",
        "source_type": "extension",
        "confidence": 0.73,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Sorghum + Pigeonpea ----
    {
        "current_crop": "SORGHUM",
        "companion_crop": "PIGEONPEA",
        "water_compatibility": 0.82,
        "nitrogen_benefit": 0.85,
        "root_complementarity": 0.88,
        "canopy_compatibility": 0.80,
        "pest_benefit": 0.68,
        "soil_compatibility": 0.83,
        "drought_tolerance": 0.85,
        "light_compatibility": 0.76,
        "overall_score": 0.83,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["loam", "sandy_loam", "red_soil", "vertisol"],
        "suitable_regions": ["dryland"],
        "min_rainfall_mm": 350,
        "max_rainfall_mm": 1000,
        "agronomic_notes": (
            "One of the most extensively studied intercropping systems in semi-arid "
            "tropical agriculture. Sorghum's early, shallow-rooted rapid growth "
            "complements pigeonpea's slower, deep-rooted long-duration growth, "
            "giving strong land-equivalent-ratio gains and good performance under "
            "dryland/water-stressed conditions."
        ),
        "source_reference": "ICRISAT Sorghum/Pigeonpea Intercropping Studies; Natarajan & Willey (1980)",
        "source_type": "peer_reviewed",
        "confidence": 0.90,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Maize + Beans ----
    {
        "current_crop": "MAIZE",
        "companion_crop": "BEANS",
        "water_compatibility": 0.76,
        "nitrogen_benefit": 0.85,
        "root_complementarity": 0.80,
        "canopy_compatibility": 0.72,
        "pest_benefit": 0.65,
        "soil_compatibility": 0.78,
        "drought_tolerance": 0.60,
        "light_compatibility": 0.70,
        "overall_score": 0.76,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["loam", "sandy_loam", "clay_loam"],
        "suitable_regions": None,
        "min_rainfall_mm": 400,
        "max_rainfall_mm": 1200,
        "agronomic_notes": (
            "A globally traditional cereal-legume pairing (the 'milpa' system in its "
            "maize-beans-squash form). Climbing bean varieties use maize stalks as a "
            "trellis; nitrogen fixation benefits the following maize crop. Beans are "
            "less drought-tolerant than maize, so this pairing performs best under "
            "adequate — not deficit — rainfall."
        ),
        "source_reference": "CIMMYT/CIAT Cereal-Legume Intercropping Reviews; Francis (1986)",
        "source_type": "peer_reviewed",
        "confidence": 0.85,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Sugarcane + Soybean ----
    {
        "current_crop": "SUGARCANE",
        "companion_crop": "SOYBEAN",
        "water_compatibility": 0.70,
        "nitrogen_benefit": 0.78,
        "root_complementarity": 0.80,
        "canopy_compatibility": 0.75,
        "pest_benefit": 0.58,
        "soil_compatibility": 0.75,
        "drought_tolerance": 0.55,
        "light_compatibility": 0.72,
        "overall_score": 0.72,
        "suitable_seasons": ["KHARIF", "ANNUAL"],
        "suitable_soil_types": ["loam", "clay_loam", "alluvial"],
        "suitable_regions": None,
        "min_rainfall_mm": 500,
        "max_rainfall_mm": 1500,
        "agronomic_notes": (
            "Soybean is grown in the wide inter-row space during sugarcane's slow "
            "early establishment phase, providing early income and nitrogen "
            "contribution before the sugarcane canopy closes."
        ),
        "source_reference": "Sugarcane Breeding Institute (ICAR-SBI) Intercropping Recommendations",
        "source_type": "extension",
        "confidence": 0.70,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },

    # ---- Groundnut + Castor ----
    {
        "current_crop": "GROUNDNUT",
        "companion_crop": "CASTOR",
        "water_compatibility": 0.80,
        "nitrogen_benefit": 0.55,
        "root_complementarity": 0.75,
        "canopy_compatibility": 0.70,
        "pest_benefit": 0.62,
        "soil_compatibility": 0.78,
        "drought_tolerance": 0.80,
        "light_compatibility": 0.68,
        "overall_score": 0.72,
        "suitable_seasons": ["KHARIF"],
        "suitable_soil_types": ["sandy_loam", "red_soil", "loam"],
        "suitable_regions": ["dryland"],
        "min_rainfall_mm": 300,
        "max_rainfall_mm": 900,
        "agronomic_notes": (
            "A traditional dryland oilseed intercrop in semi-arid India. Castor's "
            "tall, sparse canopy allows enough light penetration for groundnut's "
            "ground-cover growth habit, and both crops tolerate moisture deficit "
            "reasonably well, making the pairing a common risk-spreading choice "
            "under uncertain rainfall."
        ),
        "source_reference": "Directorate of Oilseeds Research (ICAR-DOR) Dryland Cropping Systems",
        "source_type": "extension",
        "confidence": 0.68,
        "knowledge_base_version": KNOWLEDGE_BASE_VERSION,
    },
]


def get_compatible_pairs(current_crop: str) -> List[dict]:
    """Return all knowledge base entries where current_crop matches."""
    crop_upper = current_crop.upper().strip()
    return [p for p in CROP_PAIRS if p["current_crop"] == crop_upper and p.get("is_active", True) is not False]


def get_all_crops() -> List[str]:
    """Return unique list of crops in the knowledge base."""
    crops = set()
    for pair in CROP_PAIRS:
        crops.add(pair["current_crop"])
        crops.add(pair["companion_crop"])
    return sorted(list(crops))
