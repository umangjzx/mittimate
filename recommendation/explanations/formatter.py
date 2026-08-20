"""
Recommendation explanation formatter.

Renders a Recommendation row into a human-readable text card:

  #{rank} {crop}  —  {score}/100 suitability
  Why:
    - {reason}
    - {reason}
  Under current {stress_driver}: {stress_alignment_note}
  Expected benefits: {expected_benefits}
  Confidence: {confidence}%
  Source: {source_reference} ({source_type})

format_recommendation_card() is a pure function (no DB/framework dependency)
and is directly unit-testable. format_recommendation() adapts a live
Recommendation ORM row — source_reference/source_type aren't persisted on the
Recommendation row itself, so they're looked up from the knowledge base by
(current_crop, recommended_crop) unless explicitly supplied.
"""
from __future__ import annotations

from typing import List, Optional, Tuple


def format_recommendation_card(
    rank: int,
    recommended_crop: str,
    compatibility_score: Optional[float] = None,
    reasons: Optional[List[str]] = None,
    stress_driver: Optional[str] = None,
    stress_alignment_note: Optional[str] = None,
    expected_benefits: Optional[str] = None,
    confidence: Optional[float] = None,
    source_reference: Optional[str] = None,
    source_type: Optional[str] = None,
) -> str:
    """
    Build the formatted text card. Pure function — no DB/framework dependency.
    A missing optional field is simply omitted from the card, never shown as
    a placeholder.
    """
    score_str = (
        f"{compatibility_score:.0f}/100 suitability"
        if compatibility_score is not None
        else "suitability not scored"
    )
    lines = [f"#{rank} {recommended_crop}  —  {score_str}"]

    if reasons:
        lines.append("Why:")
        for reason in reasons:
            lines.append(f"  - {reason}")

    if stress_driver and stress_driver not in ("NONE", "UNKNOWN") and stress_alignment_note:
        driver_label = stress_driver.replace("_", " ").title()
        lines.append(f"Under current {driver_label}: {stress_alignment_note}")
    elif stress_alignment_note:
        lines.append(stress_alignment_note)

    if expected_benefits:
        lines.append(f"Expected benefits: {expected_benefits}")

    if confidence is not None:
        lines.append(f"Confidence: {round(confidence * 100)}%")

    if source_reference:
        source_line = f"Source: {source_reference}"
        if source_type:
            source_line += f" ({source_type.replace('_', ' ')})"
        lines.append(source_line)

    return "\n".join(lines)


def _lookup_source(current_crop: Optional[str], recommended_crop: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """Look up (source_reference, source_type) from the knowledge base for a crop pair."""
    if not current_crop or not recommended_crop:
        return None, None

    from recommendation.knowledge_base.agronomic_knowledge_base import get_compatible_pairs

    for pair in get_compatible_pairs(current_crop):
        if pair.get("companion_crop") == recommended_crop:
            return pair.get("source_reference"), pair.get("source_type")
    return None, None


def _attr(obj, key: str, default=None):
    """Read `key` from a dict or an ORM-style object with the same attribute name."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def format_recommendation(
    recommendation,
    stress_driver: Optional[str] = None,
    source_reference: Optional[str] = None,
    source_type: Optional[str] = None,
) -> str:
    """
    Format a live Recommendation row (SQLAlchemy model or plain dict with the
    same field names) into a human-readable card.

    stress_driver isn't stored on the Recommendation row — pass it explicitly
    when available (e.g. from the linked StressPrediction) to get the
    "Under current {driver}:" heading; otherwise the stress_alignment_note is
    still shown, just without that heading.

    source_reference/source_type are looked up from the knowledge base by
    (current_crop, recommended_crop) unless explicitly supplied.
    """
    current_crop = _attr(recommendation, "current_crop")
    recommended_crop = _attr(recommendation, "recommended_crop")

    if source_reference is None and source_type is None:
        source_reference, source_type = _lookup_source(current_crop, recommended_crop)

    return format_recommendation_card(
        rank=_attr(recommendation, "rank"),
        recommended_crop=recommended_crop,
        compatibility_score=_attr(recommendation, "compatibility_score"),
        reasons=_attr(recommendation, "reason_structured"),
        stress_driver=stress_driver,
        stress_alignment_note=_attr(recommendation, "stress_alignment_note"),
        expected_benefits=_attr(recommendation, "expected_benefits"),
        confidence=_attr(recommendation, "confidence"),
        source_reference=source_reference,
        source_type=source_type,
    )
