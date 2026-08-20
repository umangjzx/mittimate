"""
Report generation service — Phase 6 full implementation.

Supported formats:
  json    — complete structured report as JSON
  html    — styled HTML report via Jinja2 template
  pdf     — PDF report via ReportLab (no wkhtmltopdf dependency)
  csv     — satellite observations as CSV
  geojson — field geometry + health properties as GeoJSON Feature

PDF structure:
  Cover page
  Section 1: Field summary
  Section 2: Health score
  Section 3: Stress evidence
  Section 4: Satellite observations (last 10)
  Section 5: Recommendations (top 3)
  Section 6: Model provenance
  Section 7: Disclaimer

The HTML template is at backend/app/templates/field_report.html.
PDF is rendered directly with ReportLab — no headless browser needed.
"""
from __future__ import annotations

import csv
import io
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import JSONResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.health_service import HealthService
from app.services.recommendation_service import RecommendationService

# Template directory
_TEMPLATE_DIR = Path(__file__).parent.parent / "templates"


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate(self, field_id: UUID, format: str = "json") -> Response:
        """Generate a field report. format = json|html|pdf|csv|geojson"""
        ctx = await self._build_context(field_id)

        if format == "json":
            return JSONResponse(content=_serialise(ctx))

        if format == "html":
            html = _render_html(ctx)
            return Response(
                content=html,
                media_type="text/html",
                headers={
                    "Content-Disposition":
                        f'inline; filename="field_{field_id}_report.html"'
                },
            )

        if format == "pdf":
            pdf_bytes = _render_pdf(ctx)
            return Response(
                content=pdf_bytes,
                media_type="application/pdf",
                headers={
                    "Content-Disposition":
                        f'attachment; filename="field_{field_id}_report.pdf"'
                },
            )

        if format == "csv":
            csv_bytes = _render_csv(ctx)
            return Response(
                content=csv_bytes,
                media_type="text/csv",
                headers={
                    "Content-Disposition":
                        f'attachment; filename="field_{field_id}_observations.csv"'
                },
            )

        if format == "geotiff":
            return JSONResponse(
                status_code=501,
                content={
                    "error": "not_implemented",
                    "message": (
                        "GeoTIFF export requires per-pixel raster data from Google Earth "
                        "Engine, which is not persisted by the current pipeline (only "
                        "per-observation index summaries are stored). Full GeoTIFF export "
                        "is planned for Phase 7, once raw raster tiles are retained. "
                        "Use format=geojson for field geometry + latest health properties, "
                        "or format=csv for the underlying observation values."
                    ),
                },
            )

        if format == "geojson":
            from app.repositories.field_repo import FieldRepository
            field_repo = FieldRepository(self.db)
            geojson_geom = await field_repo.get_geometry_as_geojson(field_id)
            feature = {
                "type": "Feature",
                "geometry": geojson_geom,
                "properties": _serialise(ctx.get("overview", {})),
            }
            return JSONResponse(
                content={"type": "FeatureCollection", "features": [feature]}
            )

        raise HTTPException(status_code=400, detail=f"Unsupported format: {format}")

    # -----------------------------------------------------------------------
    # Context builder
    # -----------------------------------------------------------------------

    async def _build_context(self, field_id: UUID) -> dict:
        """Collect all data needed for every report format."""
        health_svc = HealthService(self.db)
        rec_svc = RecommendationService(self.db)

        overview = await health_svc.get_field_health_overview(field_id)
        timeseries = await health_svc.get_timeseries(field_id, days=180)
        recommendations = await rec_svc.get_recommendations(field_id)

        # Load full field record for soil/season fields not in overview
        from app.repositories.field_repo import FieldRepository
        field_repo = FieldRepository(self.db)
        field = await field_repo.get_by_id(field_id)

        # Latest stress prediction for provenance
        from sqlalchemy import select, desc
        from app.models.prediction import StressPrediction
        pred_result = await self.db.execute(
            select(StressPrediction)
            .where(StressPrediction.field_id == field_id)
            .order_by(desc(StressPrediction.prediction_date), desc(StressPrediction.created_at))
            .limit(1)
        )
        pred = pred_result.scalar_one_or_none()

        generated_at = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")

        # Data freshness
        obs_list = timeseries.observations
        freshness = "No observations"
        if obs_list:
            from datetime import date
            days_ago = (date.today() - obs_list[-1].date).days
            freshness = f"Latest observation {days_ago} day{'s' if days_ago != 1 else ''} ago"

        # Score CSS class for HTML template
        score = overview.health_score
        if score is None:
            score_css = "no-data"
        elif score >= 80:
            score_css = "excellent"
        elif score >= 65:
            score_css = "good"
        elif score >= 50:
            score_css = "watch"
        elif score >= 30:
            score_css = "at-risk"
        else:
            score_css = "critical"

        return {
            "field_id": str(field_id),
            "field": {
                "field_name": field.field_name if field else str(field_id),
                "crop": field.crop if field else None,
                "crop_variety": field.crop_variety if field else None,
                "season": field.season.value if field and field.season else None,
                "sowing_date": str(field.sowing_date) if field and field.sowing_date else None,
                "district": field.district if field else None,
                "state": field.state if field else None,
                "area_ha": field.area_ha if field else None,
                "soil_type": field.soil_type if field else None,
            },
            "overview": overview.model_dump(mode="json"),
            "observations": [o.model_dump(mode="json") for o in obs_list],
            "recommendations": recommendations.recommendations,
            "rec_disclaimer": recommendations.disclaimer,
            "timeseries_count": len(obs_list),
            "generated_at": generated_at,
            "data_freshness": freshness,
            "score_css": score_css,
            "is_demo": overview.is_demo,
            "explanation": overview.explanation.model_dump(mode="json") if overview.explanation else None,
            "model_info": {
                "method": pred.prediction_method.value if pred else "—",
                "model_version": pred.model_version if pred else "—",
                "feature_version": pred.feature_version if pred else "—",
                "kb_version": (
                    recommendations.recommendations[0].knowledge_base_version
                    if recommendations.recommendations else "—"
                ),
            },
            "report_type": "field_health_report",
        }


# ---------------------------------------------------------------------------
# HTML renderer
# ---------------------------------------------------------------------------

def _render_html(ctx: dict) -> str:
    try:
        from jinja2 import Environment, FileSystemLoader, select_autoescape
    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="Jinja2 is not installed. Run: pip install jinja2",
        )

    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("field_report.html")

    # Pass recommendations as dicts for Jinja2
    recs = [
        r.model_dump(mode="json") if hasattr(r, "model_dump") else r
        for r in ctx.get("recommendations", [])
    ]

    return template.render(
        field=ctx["field"],
        overview=ctx["overview"],
        observations=ctx["observations"][:20],  # cap at 20 rows in HTML
        recommendations=recs[:3],
        rec_disclaimer=ctx["rec_disclaimer"],
        explanation=ctx["explanation"],
        model_info=ctx["model_info"],
        timeseries_count=ctx["timeseries_count"],
        generated_at=ctx["generated_at"],
        data_freshness=ctx["data_freshness"],
        score_css=ctx["score_css"],
        is_demo=ctx["is_demo"],
    )


# ---------------------------------------------------------------------------
# PDF renderer (ReportLab — no wkhtmltopdf)
# ---------------------------------------------------------------------------

def _render_pdf(ctx: dict) -> bytes:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm, mm
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
            HRFlowable, KeepTogether,
        )
        from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="ReportLab is not installed. Run: pip install reportlab",
        )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
        title=f"Field Report — {ctx['field']['field_name']}",
    )

    # ---- Styles ----
    styles = getSampleStyleSheet()
    GREEN_DARK = colors.HexColor("#166534")
    GREEN_LIGHT = colors.HexColor("#dcfce7")
    SLATE_DARK = colors.HexColor("#0f172a")
    SLATE_MID = colors.HexColor("#64748b")
    YELLOW_BG = colors.HexColor("#fef9c3")
    YELLOW_BORDER = colors.HexColor("#fde047")

    def style(name, **kw):
        s = styles[name].clone(name + "_custom")
        for k, v in kw.items():
            setattr(s, k, v)
        return s

    h1 = style("Title", fontSize=18, textColor=GREEN_DARK, spaceAfter=4)
    h2 = style("Heading2", fontSize=11, textColor=GREEN_DARK,
               borderPad=2, spaceAfter=6, spaceBefore=14)
    body = style("Normal", fontSize=10, textColor=SLATE_DARK, leading=14)
    small = style("Normal", fontSize=8, textColor=SLATE_MID, leading=11)
    bold = style("Normal", fontSize=10, textColor=SLATE_DARK,
                 leading=14, fontName="Helvetica-Bold")

    story = []

    def hr():
        story.append(HRFlowable(color=GREEN_LIGHT, thickness=1.5, spaceAfter=6))

    def section(title: str):
        story.append(Spacer(1, 6))
        story.append(Paragraph(title, h2))
        hr()

    # ---- Cover ----
    field = ctx["field"]
    story.append(Paragraph(f"Field Report", small))
    story.append(Spacer(1, 3))
    story.append(Paragraph(field["field_name"], h1))
    story.append(Paragraph(
        f"Generated: {ctx['generated_at']}   |   "
        f"District: {field.get('district') or '—'}   |   "
        f"Crop: {field.get('crop') or '—'}",
        small,
    ))
    if ctx["is_demo"]:
        story.append(Spacer(1, 6))
        story.append(Paragraph(
            "⚗ DEMO MODE — Synthetic data only. Not real satellite observations.",
            style("Normal", fontSize=9, textColor=colors.HexColor("#92400e"),
                  backColor=YELLOW_BG, borderPad=4),
        ))
    story.append(Spacer(1, 12))

    # ---- Section 1: Field Summary ----
    section("1 · Field Summary")
    summary_data = [
        ["Field Name",  field["field_name"],   "District",    f"{field.get('district') or '—'}{', ' + field['state'] if field.get('state') else ''}"],
        ["Crop",        field.get("crop") or "—",  "Season", field.get("season") or "—"],
        ["Area",        f"{field['area_ha']:.2f} ha" if field.get("area_ha") else "—",
                        "Sowing Date",  field.get("sowing_date") or "—"],
        ["Soil Type",   field.get("soil_type") or "—",
                        "Last Observation", ctx["overview"].get("latest_observation_date") or "—"],
    ]
    t = Table(summary_data, colWidths=[3.5*cm, 5.5*cm, 3.5*cm, 5.5*cm])
    t.setStyle(TableStyle([
        ("FONTNAME",  (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME",  (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME",  (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE",  (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), SLATE_MID),
        ("TEXTCOLOR", (2, 0), (2, -1), SLATE_MID),
        ("VALIGN",    (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#e2e8f0")),
        ("TOPPADDING",  (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)

    # ---- Section 2: Health Score ----
    section("2 · Crop Health Assessment")
    ov = ctx["overview"]
    score = ov.get("health_score")
    if score is not None:
        stress_cls = (ov.get("stress_class") or "—")
        if hasattr(stress_cls, "value"):
            stress_cls = stress_cls.value
        stress_drv = (ov.get("stress_driver") or "—")
        if hasattr(stress_drv, "value"):
            stress_drv = stress_drv.value

        SCORE_COLORS = {
            "excellent": colors.HexColor("#166534"),
            "good":      colors.HexColor("#15803d"),
            "watch":     colors.HexColor("#92400e"),
            "at-risk":   colors.HexColor("#7c2d12"),
            "critical":  colors.HexColor("#7f1d1d"),
        }
        score_color = SCORE_COLORS.get(ctx["score_css"], GREEN_DARK)

        score_data = [
            [
                Paragraph(f'<font size="28" color="{score_color.hexval()}">'
                          f'<b>{int(round(score))}</b></font><br/>'
                          f'<font size="9" color="#64748b">/100</font>', styles["Normal"]),
                Paragraph(
                    f'<b>{ov.get("health_category") or "—"}</b><br/>'
                    f'<font size="9" color="#475569">'
                    f'Stress: {stress_cls.replace("_", " ").title()}  ·  '
                    f'Driver: {stress_drv.replace("_", " ").title()}</font><br/>'
                    f'<font size="8" color="#94a3b8">'
                    f'Confidence: {int(round(ov["confidence"] * 100))}%  ·  '
                    f'Data Quality: {ov.get("data_quality_pct") or "—"}%</font>'
                    if ov.get("confidence") else
                    f'<b>{ov.get("health_category") or "—"}</b>',
                    styles["Normal"],
                ),
            ]
        ]
        ht = Table(score_data, colWidths=[2.5*cm, 15*cm])
        ht.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BACKGROUND", (0, 0), (-1, -1), GREEN_LIGHT),
            ("ROUNDEDCORNERS", [5]),
            ("TOPPADDING",    (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING",   (0, 0), (-1, -1), 12),
        ]))
        story.append(ht)
    else:
        story.append(Paragraph(
            "No health assessment available. Run field analysis to generate a prediction.",
            small,
        ))

    # ---- Section 3: Stress Evidence ----
    exp = ctx.get("explanation")
    if exp and exp.get("main_evidence"):
        section("3 · Stress Evidence")
        ev_data = [["Indicator", "Value", "Deviation", "Interpretation", "Weight"]]
        for ev in exp["main_evidence"]:
            ev_data.append([
                ev.get("indicator", ""),
                f'{ev["value"]:.3f}' if ev.get("value") is not None else "—",
                ev.get("deviation", "—"),
                ev.get("interpretation", ""),
                ev.get("weight", ""),
            ])
        et = Table(ev_data, colWidths=[3*cm, 1.8*cm, 4.5*cm, 6.5*cm, 2.2*cm])
        et.setStyle(TableStyle([
            ("BACKGROUND",  (0, 0), (-1, 0), GREEN_DARK),
            ("TEXTCOLOR",   (0, 0), (-1, 0), colors.white),
            ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",    (0, 0), (-1, -1), 8),
            ("VALIGN",      (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#e2e8f0")),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING",   (0, 0), (-1, -1), 4),
        ]))
        story.append(et)

    # ---- Section 4: Observations (last 10) ----
    section("4 · Satellite Observations (latest 10)")
    obs_list = ctx["observations"][-10:]
    if obs_list:
        obs_headers = ["Date", "Source", "NDVI", "NDRE", "NDMI", "VV", "VH", "Cloud%", "Quality"]
        obs_data = [obs_headers]
        for obs in reversed(obs_list):
            def fmt(v, dec=3): return f"{v:.{dec}f}" if v is not None else "—"
            obs_data.append([
                str(obs.get("date", "—")),
                obs.get("source", "—"),
                fmt(obs.get("ndvi")),
                fmt(obs.get("ndre")),
                fmt(obs.get("ndmi")),
                fmt(obs.get("vv"), 1),
                fmt(obs.get("vh"), 1),
                f'{obs["cloud_percentage"]:.0f}%' if obs.get("cloud_percentage") is not None else "—",
                f'{obs["data_quality_score"]*100:.0f}%' if obs.get("data_quality_score") is not None else "—",
            ])
        col_w = [2.5*cm, 2*cm, 1.8*cm, 1.8*cm, 1.8*cm, 1.8*cm, 1.8*cm, 1.6*cm, 1.6*cm]
        ot = Table(obs_data, colWidths=col_w)
        ot.setStyle(TableStyle([
            ("BACKGROUND",  (0, 0), (-1, 0), GREEN_DARK),
            ("TEXTCOLOR",   (0, 0), (-1, 0), colors.white),
            ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME",    (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE",    (0, 0), (-1, -1), 7.5),
            ("ALIGN",       (2, 0), (-1, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#e2e8f0")),
            ("TOPPADDING",    (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING",   (0, 0), (-1, -1), 3),
        ]))
        story.append(ot)
    else:
        story.append(Paragraph("No observations available.", small))

    # ---- Section 5: Recommendations ----
    section("5 · Intercropping Recommendations")
    recs = ctx["recommendations"]
    if recs:
        for rec in recs[:3]:
            if hasattr(rec, "model_dump"):
                rec = rec.model_dump(mode="json")
            reasons = rec.get("reason_structured") or (
                [r.strip() for r in rec["reason"].split(";")] if rec.get("reason") else []
            )
            reason_text = "  •  ".join(reasons[:4]) if reasons else "—"
            score_val = int(round(rec["compatibility_score"])) if rec.get("compatibility_score") else "—"
            rec_block = [
                [
                    Paragraph(f'<b>#{rec["rank"]} {rec["recommended_crop"]}</b>', bold),
                    Paragraph(f'<font size="14" color="#166534"><b>{score_val}</b></font>'
                              f'<font size="8" color="#64748b">/100</font>', styles["Normal"]),
                ],
                [
                    Paragraph(reason_text, small),
                    "",
                ],
            ]
            if rec.get("stress_alignment_note"):
                rec_block.append([
                    Paragraph(f'⚡ {rec["stress_alignment_note"]}',
                              style("Normal", fontSize=8, textColor=colors.HexColor("#d97706"))),
                    "",
                ])
            rt = Table(rec_block, colWidths=[14.5*cm, 3*cm])
            rt.setStyle(TableStyle([
                ("VALIGN",      (0, 0), (-1, -1), "TOP"),
                ("ALIGN",       (1, 0), (1, 0), "RIGHT"),
                ("BACKGROUND",  (0, 0), (-1, -1), colors.HexColor("#f0fdf4")),
                ("BOX",         (0, 0), (-1, -1), 0.8, colors.HexColor("#bbf7d0")),
                ("ROUNDEDCORNERS", [4]),
                ("TOPPADDING",    (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING",   (0, 0), (-1, -1), 8),
                ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
            ]))
            story.append(rt)
            story.append(Spacer(1, 6))
        story.append(Paragraph(ctx["rec_disclaimer"], small))
    else:
        story.append(Paragraph(
            "No recommendations available. Ensure the field has a crop assigned and analysis has run.",
            small,
        ))

    # ---- Section 6: Provenance ----
    section("6 · Model & Data Provenance")
    mi = ctx["model_info"]
    prov_data = [
        ["Prediction Method", mi.get("method") or "—",
         "Data Freshness", ctx["data_freshness"]],
        ["Model Version", mi.get("model_version") or "—",
         "Observations", str(ctx["timeseries_count"])],
        ["Feature Version", mi.get("feature_version") or "—",
         "KB Version", mi.get("kb_version") or "—"],
    ]
    pt = Table(prov_data, colWidths=[3.5*cm, 5.5*cm, 3.5*cm, 5.5*cm])
    pt.setStyle(TableStyle([
        ("FONTSIZE",  (0, 0), (-1, -1), 9),
        ("FONTNAME",  (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME",  (2, 0), (2, -1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 0), (0, -1), SLATE_MID),
        ("TEXTCOLOR", (2, 0), (2, -1), SLATE_MID),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#e2e8f0")),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(pt)

    # ---- Section 7: Disclaimer ----
    section("7 · Disclaimer")
    disclaimer_text = (
        "This is an AI-generated remote-sensing assessment based on satellite imagery analysis. "
        "It should be verified through field inspection or consultation with a qualified agronomist "
        "before making high-impact agricultural decisions. Satellite imagery provides indirect "
        "evidence of crop stress — it cannot substitute for direct field observation."
    )
    if ctx["is_demo"]:
        disclaimer_text += (
            " DEMO DATA NOTICE: This report contains synthetic demo data (is_demo=true). "
            "It does not represent real satellite observations or actual field conditions."
        )
    disc_t = Table(
        [[Paragraph(disclaimer_text, style("Normal", fontSize=9, textColor=colors.HexColor("#92400e")))]],
    )
    disc_t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), YELLOW_BG),
        ("BOX",        (0, 0), (-1, -1), 1, YELLOW_BORDER),
        ("TOPPADDING",    (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING",   (0, 0), (-1, -1), 10),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 10),
    ]))
    story.append(disc_t)

    doc.build(story)
    buffer.seek(0)
    return buffer.read()


# ---------------------------------------------------------------------------
# CSV renderer
# ---------------------------------------------------------------------------

def _render_csv(ctx: dict) -> str:
    obs_list = ctx.get("observations", [])
    if not obs_list:
        return "date,source,ndvi,gndvi,evi,savi,ndre,ndwi,ndmi,vv,vh,rainfall_mm,temperature_c,cloud_percentage,data_quality_score,is_demo\n"

    fieldnames = [
        "date", "source", "ndvi", "gndvi", "evi", "savi",
        "ndre", "ndwi", "ndmi", "vv", "vh", "vh_vv_ratio",
        "rainfall_mm", "temperature_c", "rainfall_anomaly_pct",
        "cloud_percentage", "data_quality_score", "is_demo",
    ]
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for obs in obs_list:
        writer.writerow({k: obs.get(k) for k in fieldnames})
    return output.getvalue()


# ---------------------------------------------------------------------------
# JSON serialisation helper
# ---------------------------------------------------------------------------

def _serialise(obj: Any) -> Any:
    """Recursively make an object JSON-serialisable."""
    import enum
    import uuid
    from datetime import date, datetime

    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if isinstance(obj, enum.Enum):
        return obj.value
    if hasattr(obj, "model_dump"):
        return _serialise(obj.model_dump(mode="json"))
    if isinstance(obj, dict):
        return {k: _serialise(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_serialise(v) for v in obj]
    return str(obj)
