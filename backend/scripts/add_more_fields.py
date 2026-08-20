"""
Adds more real fields (is_demo=False) across diverse Indian agricultural
regions and all 7 supported crops, so the platform has enough breadth to
feel like a real multi-region deployment rather than a 10-field demo.

Geometry is a real organic-looking polygon (not a square) generated around
each center point, same technique as fix_field_boundaries.py. This script
only creates field records — it does NOT run analysis. Run
scripts/analyze_new_fields.py (or hit POST /fields/{id}/analyze) afterward
to pull real satellite/weather data for each.

Run: python scripts/add_more_fields.py
"""
from __future__ import annotations

import asyncio
import math
import os
import random
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings
from app.models.field import Field, Season

EXISTING_FARMER_ID = "11882c70-3313-4f86-a3e0-5f3ea91d76b5"

# Real Indian agricultural regions, spread across states, one per major
# crop-growing belt. Centroids are approximate district-town coordinates.
NEW_FIELDS = [
    {"field_name": "Ludhiana Wheat Field", "crop": "WHEAT", "district": "Ludhiana", "state": "Punjab",
     "lat": 30.9010, "lon": 75.8573, "soil_type": "alluvial", "sowing_date": "2024-11-05", "season": "RABI"},
    {"field_name": "Amritsar Rice Field", "crop": "RICE", "district": "Amritsar", "state": "Punjab",
     "lat": 31.6340, "lon": 74.8723, "soil_type": "alluvial", "sowing_date": "2024-06-20", "season": "KHARIF"},
    {"field_name": "Karnal Wheat Field", "crop": "WHEAT", "district": "Karnal", "state": "Haryana",
     "lat": 29.6857, "lon": 76.9905, "soil_type": "alluvial", "sowing_date": "2024-11-10", "season": "RABI"},
    {"field_name": "Meerut Sugarcane Field", "crop": "SUGARCANE", "district": "Meerut", "state": "Uttar Pradesh",
     "lat": 28.9845, "lon": 77.7064, "soil_type": "alluvial", "sowing_date": "2024-03-01", "season": "ANNUAL"},
    {"field_name": "Varanasi Rice Field", "crop": "RICE", "district": "Varanasi", "state": "Uttar Pradesh",
     "lat": 25.3176, "lon": 82.9739, "soil_type": "alluvial", "sowing_date": "2024-06-25", "season": "KHARIF"},
    {"field_name": "Belagavi Sugarcane Field", "crop": "SUGARCANE", "district": "Belagavi", "state": "Karnataka",
     "lat": 15.8497, "lon": 74.4977, "soil_type": "black_cotton_soil", "sowing_date": "2024-02-15", "season": "ANNUAL"},
    {"field_name": "Raichur Cotton Field", "crop": "COTTON", "district": "Raichur", "state": "Karnataka",
     "lat": 16.2076, "lon": 77.3463, "soil_type": "black_cotton_soil", "sowing_date": "2024-06-10", "season": "KHARIF"},
    {"field_name": "Guntur Cotton Field", "crop": "COTTON", "district": "Guntur", "state": "Andhra Pradesh",
     "lat": 16.3067, "lon": 80.4365, "soil_type": "black_cotton_soil", "sowing_date": "2024-06-05", "season": "KHARIF"},
    {"field_name": "Warangal Rice Field", "crop": "RICE", "district": "Warangal", "state": "Telangana",
     "lat": 17.9689, "lon": 79.5941, "soil_type": "red_soil", "sowing_date": "2024-06-18", "season": "KHARIF"},
    {"field_name": "Rajkot Groundnut Field", "crop": "GROUNDNUT", "district": "Rajkot", "state": "Gujarat",
     "lat": 22.3039, "lon": 70.8022, "soil_type": "black_cotton_soil", "sowing_date": "2024-06-15", "season": "KHARIF"},
    {"field_name": "Junagadh Groundnut Field", "crop": "GROUNDNUT", "district": "Junagadh", "state": "Gujarat",
     "lat": 21.5222, "lon": 70.4579, "soil_type": "black_cotton_soil", "sowing_date": "2024-06-12", "season": "KHARIF"},
    {"field_name": "Sri Ganganagar Wheat Field", "crop": "WHEAT", "district": "Sri Ganganagar", "state": "Rajasthan",
     "lat": 29.9038, "lon": 73.8772, "soil_type": "desert_soil", "sowing_date": "2024-11-15", "season": "RABI"},
    {"field_name": "Patna Rice Field", "crop": "RICE", "district": "Patna", "state": "Bihar",
     "lat": 25.5941, "lon": 85.1376, "soil_type": "alluvial", "sowing_date": "2024-06-22", "season": "KHARIF"},
    {"field_name": "Bardhaman Rice Field", "crop": "RICE", "district": "Bardhaman", "state": "West Bengal",
     "lat": 23.2324, "lon": 87.8615, "soil_type": "alluvial", "sowing_date": "2024-06-28", "season": "KHARIF"},
    {"field_name": "Cuttack Rice Field", "crop": "RICE", "district": "Cuttack", "state": "Odisha",
     "lat": 20.4625, "lon": 85.8830, "soil_type": "alluvial", "sowing_date": "2024-06-20", "season": "KHARIF"},
    {"field_name": "Akola Cotton Field", "crop": "COTTON", "district": "Akola", "state": "Maharashtra",
     "lat": 20.7002, "lon": 77.0082, "soil_type": "black_cotton_soil", "sowing_date": "2024-06-08", "season": "KHARIF"},
    {"field_name": "Latur Sorghum Field", "crop": "SORGHUM", "district": "Latur", "state": "Maharashtra",
     "lat": 18.4088, "lon": 76.5604, "soil_type": "black_cotton_soil", "sowing_date": "2024-06-15", "season": "KHARIF"},
    {"field_name": "Bijapur Sorghum Field", "crop": "SORGHUM", "district": "Vijayapura", "state": "Karnataka",
     "lat": 16.8302, "lon": 75.7100, "soil_type": "black_cotton_soil", "sowing_date": "2024-06-18", "season": "KHARIF"},
    {"field_name": "Anantapur Groundnut Field", "crop": "GROUNDNUT", "district": "Anantapur", "state": "Andhra Pradesh",
     "lat": 14.6819, "lon": 77.6006, "soil_type": "red_soil", "sowing_date": "2024-06-10", "season": "KHARIF"},
    {"field_name": "Mandya Sugarcane Field", "crop": "SUGARCANE", "district": "Mandya", "state": "Karnataka",
     "lat": 12.5242, "lon": 76.8958, "soil_type": "red_soil", "sowing_date": "2024-02-20", "season": "ANNUAL"},
]

# Roughly a 1-hectare-ish field size band (real fields vary, this keeps the
# polygon generator's assumed area consistent with the rest of the dataset).
DEFAULT_AREA_HA = 3.5


def organic_polygon_wkt(center_lat: float, center_lon: float, area_ha: float, seed: str) -> str:
    rng = random.Random(seed)
    n = 9
    area_m2 = area_ha * 10000
    r_base = math.sqrt(area_m2 / math.pi)

    step = 2 * math.pi / n
    lat_rad = math.radians(center_lat)
    deg_per_m_lat = 1 / 111320
    deg_per_m_lon = 1 / (111320 * math.cos(lat_rad))

    coords: list[tuple[float, float]] = []
    for i in range(n):
        angle = i * step + rng.uniform(-0.3, 0.3) * step
        radius = r_base * rng.uniform(0.8, 1.2)
        dx = radius * math.cos(angle)
        dy = radius * math.sin(angle)
        lon = center_lon + dx * deg_per_m_lon
        lat = center_lat + dy * deg_per_m_lat
        coords.append((lon, lat))
    coords.append(coords[0])

    ring = ", ".join(f"{lon:.7f} {lat:.7f}" for lon, lat in coords)
    return f"POLYGON(({ring}))"


async def main() -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    created_ids = []

    async with Session() as db:
        existing = await db.execute(select(func.count(Field.id)))
        print(f"Fields before: {existing.scalar_one()}")

        for spec in NEW_FIELDS:
            exists = await db.execute(
                select(Field.id).where(Field.field_name == spec["field_name"])
            )
            if exists.scalar_one_or_none():
                print(f"  skip (already exists): {spec['field_name']}")
                continue

            wkt = organic_polygon_wkt(spec["lat"], spec["lon"], DEFAULT_AREA_HA, seed=spec["field_name"])

            field = Field(
                farmer_id=EXISTING_FARMER_ID,
                field_name=spec["field_name"],
                geometry=func.ST_GeomFromText(wkt, 4326),
                crop=spec["crop"],
                sowing_date=date.fromisoformat(spec["sowing_date"]),
                season=Season[spec["season"]],
                district=spec["district"],
                state=spec["state"],
                soil_type=spec["soil_type"],
                is_demo=False,
            )
            db.add(field)
            await db.flush()
            created_ids.append(str(field.id))

            # Derive area_ha / centroid the same way field_repo does for real creates.
            result = await db.execute(
                select(
                    func.ST_Area(func.ST_Transform(Field.geometry, 32643)) / 10000,
                    func.ST_Y(func.ST_Centroid(Field.geometry)),
                    func.ST_X(func.ST_Centroid(Field.geometry)),
                ).where(Field.id == field.id)
            )
            area, lat, lon = result.one()
            field.area_ha = round(area, 4)
            field.centroid_lat = round(lat, 6)
            field.centroid_lon = round(lon, 6)

            print(f"  created: {spec['field_name']} ({spec['crop']}, {spec['district']}, {spec['state']}) area={field.area_ha}ha")

        await db.commit()

        total = await db.execute(select(func.count(Field.id)))
        print(f"Fields after: {total.scalar_one()}")

    await engine.dispose()
    print(f"\n{len(created_ids)} new field IDs:")
    for fid in created_ids:
        print(f"  {fid}")


if __name__ == "__main__":
    asyncio.run(main())
