"""
Unit tests for the recommendation explanation formatter.
Pure Python — no database required.
"""
import os
import sys

PROJECT_ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..")
sys.path.insert(0, PROJECT_ROOT)

from recommendation.explanations.formatter import format_recommendation, format_recommendation_card


class TestFormatRecommendationCard:
    def test_includes_rank_crop_and_score(self):
        card = format_recommendation_card(rank=1, recommended_crop="GROUNDNUT", compatibility_score=82.3)
        assert card.startswith("#1 GROUNDNUT")
        assert "82/100 suitability" in card

    def test_missing_score_shows_placeholder_text(self):
        card = format_recommendation_card(rank=2, recommended_crop="COWPEA", compatibility_score=None)
        assert "suitability not scored" in card

    def test_reasons_rendered_as_bullets(self):
        card = format_recommendation_card(
            rank=1, recommended_crop="GROUNDNUT", compatibility_score=80,
            reasons=["Good nitrogen synergy", "Complementary roots"],
        )
        assert "Why:" in card
        assert "  - Good nitrogen synergy" in card
        assert "  - Complementary roots" in card

    def test_no_reasons_omits_why_section(self):
        card = format_recommendation_card(rank=1, recommended_crop="GROUNDNUT", compatibility_score=80)
        assert "Why:" not in card

    def test_stress_driver_heading_shown_with_note(self):
        card = format_recommendation_card(
            rank=1, recommended_crop="GROUNDNUT", compatibility_score=80,
            stress_driver="WATER_STRESS", stress_alignment_note="Recommended for drought resilience.",
        )
        assert "Under current Water Stress: Recommended for drought resilience." in card

    def test_none_or_unknown_driver_omits_heading_but_keeps_note(self):
        card = format_recommendation_card(
            rank=1, recommended_crop="GROUNDNUT", compatibility_score=80,
            stress_driver="UNKNOWN", stress_alignment_note="Some contextual note.",
        )
        assert "Under current" not in card
        assert "Some contextual note." in card

    def test_confidence_rendered_as_percent(self):
        card = format_recommendation_card(
            rank=1, recommended_crop="GROUNDNUT", compatibility_score=80, confidence=0.85,
        )
        assert "Confidence: 85%" in card

    def test_source_with_type_rendered(self):
        card = format_recommendation_card(
            rank=1, recommended_crop="GROUNDNUT", compatibility_score=80,
            source_reference="ICRISAT Bulletin", source_type="peer_reviewed",
        )
        assert "Source: ICRISAT Bulletin (peer reviewed)" in card

    def test_missing_optional_fields_produce_minimal_card(self):
        card = format_recommendation_card(rank=3, recommended_crop="CASTOR", compatibility_score=55)
        assert "Why:" not in card
        assert "Expected benefits:" not in card
        assert "Confidence:" not in card
        assert "Source:" not in card


class TestFormatRecommendationFromRow:
    def test_dict_row_formats_and_looks_up_source(self):
        row = {
            "rank": 1,
            "current_crop": "SORGHUM",
            "recommended_crop": "GROUNDNUT",
            "compatibility_score": 78.5,
            "reason_structured": ["High drought tolerance"],
            "stress_alignment_note": "Recommended considering current WATER_STRESS conditions.",
            "expected_benefits": "Nitrogen fixation and drought resilience.",
            "confidence": 0.88,
        }
        card = format_recommendation(row, stress_driver="WATER_STRESS")
        assert "#1 GROUNDNUT" in card
        assert "78/100 suitability" in card
        assert "Under current Water Stress:" in card
        # Source looked up from the SORGHUM+GROUNDNUT knowledge base entry
        assert "Source:" in card
        assert "ICRISAT" in card

    def test_explicit_source_overrides_lookup(self):
        row = {
            "rank": 1, "current_crop": "SORGHUM", "recommended_crop": "GROUNDNUT",
            "compatibility_score": 78.5,
        }
        card = format_recommendation(row, source_reference="Custom Source", source_type="expert")
        assert "Source: Custom Source (expert)" in card

    def test_unknown_pair_has_no_source_line(self):
        row = {
            "rank": 1, "current_crop": "UNKNOWN_CROP_X", "recommended_crop": "UNKNOWN_CROP_Y",
            "compatibility_score": 50,
        }
        card = format_recommendation(row)
        assert "Source:" not in card
