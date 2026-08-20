"""
Builds a Layer-B training dataset by DISTILLATION, not fabrication.

Every row's feature vector comes from a real historical satellite/weather
observation for a real field. Every row's label is Layer A's own rule-based
classification (ml/inference/stress_predictor.predict_stress_rule_based),
applied to that same real observation — not an invented ground truth.

This does not create an independently-validated stress classifier. It trains
a Random Forest to reproduce Layer A's real, validated rule logic in a
smoother, learned form. See docs/MODEL_CARD.md for how this must be described.

Run: python scripts/build_distillation_dataset.py
"""
from __future__ import annotations

import asyncio
import csv
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings
from app.models.field import Field
from app.models.satellite import SatelliteObservation
from app.services.baseline_service import BaselineService
from app.services.feature_service import assemble_feature_vector
from ml.inference.stress_predictor import predict_stress_rule_based
from ml.training.train_stress_model import FEATURE_COLUMNS

OUTPUT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "..", "data", "features", "training_v1_distilled.csv"
)


def obs_to_dict(obs: SatelliteObservation) -> dict:
    return {
        "date": obs.observation_date,
        "ndvi": obs.ndvi,
        "gndvi": obs.gndvi,
        "evi": obs.evi,
        "savi": obs.savi,
        "ndre": obs.ndre,
        "ndwi": obs.ndwi,
        "ndmi": obs.ndmi,
        "vv": obs.vv,
        "vh": obs.vh,
        "vh_vv_ratio": obs.vh_vv_ratio,
        "rainfall_mm": obs.rainfall_mm,
        "temperature_c": obs.temperature_c,
        "rainfall_anomaly_pct": obs.rainfall_anomaly_pct,
    }


async def main() -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    rows: list[dict] = []

    async with Session() as db:
        fields_result = await db.execute(select(Field).where(Field.is_demo.is_(False)))
        fields = fields_result.scalars().all()
        print(f"Found {len(fields)} real fields")

        baseline_svc = BaselineService(db)

        for field in fields:
            obs_result = await db.execute(
                select(SatelliteObservation)
                .where(SatelliteObservation.field_id == field.id)
                .order_by(SatelliteObservation.observation_date.asc())
            )
            observations = obs_result.scalars().all()
            if not observations:
                continue

            obs_dicts = [obs_to_dict(o) for o in observations]
            field_rows = 0

            for i in range(len(obs_dicts)):
                window = obs_dicts[: i + 1]
                as_of_date = window[-1]["date"]

                baseline = await baseline_svc.get_baseline_for_observation(
                    field_id=field.id,
                    observation_date=as_of_date,
                    sowing_date=field.sowing_date,
                    crop=field.crop or "UNKNOWN",
                    season=field.season.value if field.season else "UNKNOWN",
                )
                baseline_stats = {}
                if baseline:
                    baseline_stats = {
                        "mean_ndvi": baseline.mean_ndvi, "std_ndvi": baseline.std_ndvi,
                        "mean_ndmi": baseline.mean_ndmi, "std_ndmi": baseline.std_ndmi,
                        "mean_ndre": baseline.mean_ndre, "std_ndre": baseline.std_ndre,
                    }

                features = assemble_feature_vector(
                    observations=window,
                    baseline_stats=baseline_stats,
                    sowing_date=field.sowing_date,
                )
                if not features:
                    continue

                # Skip rows with no anomaly signal at all — Layer A can't
                # classify these, so distilling from an undefined label
                # would inject noise rather than signal.
                if features.get("ndvi_z_score") is None:
                    continue

                pseudo_label = predict_stress_rule_based(
                    ndvi_z_score=features.get("ndvi_z_score"),
                    ndmi_z_score=features.get("ndmi_z_score"),
                    ndre_z_score=features.get("ndre_z_score"),
                    ndvi_consecutive_declines=features.get("ndvi_consecutive_declines", 0) or 0,
                    rainfall_anomaly_pct=features.get("rainfall_anomaly_pct"),
                )

                row = {col: features.get(col) for col in FEATURE_COLUMNS}
                row["stress_class"] = pseudo_label["stress_class"]
                row["field_id"] = str(field.id)
                rows.append(row)
                field_rows += 1

            print(f"  {field.field_name}: {len(observations)} observations -> {field_rows} labeled rows")

    await engine.dispose()

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    fieldnames = FEATURE_COLUMNS + ["stress_class", "field_id"]
    with open(OUTPUT_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWrote {len(rows)} rows to {os.path.abspath(OUTPUT_PATH)}")

    from collections import Counter
    label_counts = Counter(r["stress_class"] for r in rows)
    print(f"Label distribution: {dict(label_counts)}")


if __name__ == "__main__":
    asyncio.run(main())
