"""
AI narrative layer — OpenRouter-backed natural-language explanations.

Scope, deliberately narrow: this service writes human-readable prose ABOUT
numbers that have already been computed by the real pipeline (rule-based
Layer A, the distilled Random Forest, the recommendation engine). It is
never asked to produce a stress class, health score, confidence value, or
any other figure — those come from real_data passed in, and the prompt
instructs the model to use only those numbers, not invent new ones.

A missing/invalid API key or a failed request must never break the field
detail page — get_field_narrative() returns a clear "unavailable" result
instead of raising, so a demo doesn't die on a network hiccup.
"""
from __future__ import annotations

from typing import Optional

import aiohttp

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _build_prompt(real_data: dict) -> str:
    field_name = real_data.get("field_name", "this field")
    crop = real_data.get("crop") or "an unspecified crop"
    health_score = real_data.get("health_score")
    stress_class = real_data.get("stress_class")
    stress_driver = real_data.get("stress_driver")
    confidence = real_data.get("confidence")
    ndvi = real_data.get("latest_ndvi")
    ndvi_trend = real_data.get("ndvi_trend")
    rainfall_anomaly = real_data.get("rainfall_anomaly_pct")
    top_recs = real_data.get("top_recommendations") or []
    data_quality = real_data.get("data_quality_pct")

    lines = [
        "You are an agricultural analyst writing a short, plain-language summary for a farmer.",
        "Use ONLY the numbers given below. Do not invent, estimate, or guess any figure that "
        "isn't explicitly provided. If something isn't given, don't mention a specific value for it.",
        "Write 3-5 sentences, plain language, no bullet points, no markdown, no headers.",
        "",
        f"Field: {field_name}",
        f"Crop: {crop}",
        f"Health score: {health_score if health_score is not None else 'not available'} out of 100",
        f"Stress classification: {stress_class or 'not available'}",
        f"Likely stress driver: {stress_driver or 'not available'}",
        f"Prediction confidence: {confidence if confidence is not None else 'not available'}",
        f"Latest NDVI reading: {ndvi if ndvi is not None else 'not available'}",
        f"NDVI trend: {ndvi_trend or 'not available'}",
        f"Rainfall anomaly vs. normal: {rainfall_anomaly if rainfall_anomaly is not None else 'not available'}%",
        f"Data quality score: {data_quality if data_quality is not None else 'not available'}%",
    ]
    if top_recs:
        lines.append(f"Top companion-crop recommendations already generated: {', '.join(top_recs)}")

    lines.append(
        "\nWrite the summary now, referencing only the numbers above. If a value says "
        "'not available', don't guess a number for it — just omit it from the summary."
    )
    return "\n".join(lines)


async def get_field_narrative(real_data: dict) -> dict:
    """
    Returns {available: bool, narrative: str|None, reason: str|None, model: str|None}.
    Never raises — callers can render `reason` directly if available=False.
    """
    if not settings.OPENROUTER_API_KEY:
        return {
            "available": False,
            "narrative": None,
            "reason": "AI narrative layer is not configured (no OpenRouter API key set).",
            "model": None,
        }

    prompt = _build_prompt(real_data)

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                settings.OPENROUTER_API_URL,
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.OPENROUTER_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                    "max_tokens": 300,
                },
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status != 200:
                    body = await resp.text()
                    logger.warning("openrouter_request_failed status=%s body=%s", resp.status, body[:300])
                    return {
                        "available": False,
                        "narrative": None,
                        "reason": f"AI narrative request failed (HTTP {resp.status}).",
                        "model": None,
                    }
                data = await resp.json()
                narrative = data["choices"][0]["message"]["content"].strip()
                return {
                    "available": True,
                    "narrative": narrative,
                    "reason": None,
                    "model": settings.OPENROUTER_MODEL,
                }
    except Exception as e:
        logger.warning("openrouter_request_error error=%s", str(e))
        return {
            "available": False,
            "narrative": None,
            "reason": "AI narrative temporarily unavailable.",
            "model": None,
        }
