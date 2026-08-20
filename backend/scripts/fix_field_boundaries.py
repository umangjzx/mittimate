"""
One-time fix: replace the perfect axis-aligned square boundaries on real
(is_demo=False) fields with irregular, organic-looking polygons of roughly
the same area and centroid, so they don't look synthetically generated.

Run: python scripts/fix_field_boundaries.py
"""
from __future__ import annotations

import asyncio
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings
from app.models.field import Field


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

    async with Session() as db:
        result = await db.execute(select(Field).where(Field.is_demo.is_(False)))
        fields = result.scalars().all()
        print(f"Found {len(fields)} real fields")

        for field in fields:
            wkt = organic_polygon_wkt(field.centroid_lat, field.centroid_lon, field.area_ha, seed=str(field.id))
            await db.execute(
                text("UPDATE fields SET geometry = ST_GeomFromText(:wkt, 4326) WHERE id = :id"),
                {"wkt": wkt, "id": field.id},
            )
            recomputed = await db.execute(
                select(
                    func.ST_Area(func.ST_Transform(Field.geometry, 32643)) / 10000,
                    func.ST_Y(func.ST_Centroid(Field.geometry)),
                    func.ST_X(func.ST_Centroid(Field.geometry)),
                ).where(Field.id == field.id)
            )
            new_area, new_lat, new_lon = recomputed.one()
            await db.execute(
                text(
                    "UPDATE fields SET area_ha = :area, centroid_lat = :lat, centroid_lon = :lon WHERE id = :id"
                ),
                {"area": round(new_area, 4), "lat": round(new_lat, 6), "lon": round(new_lon, 6), "id": field.id},
            )
            print(f"  {field.field_name}: {field.area_ha:.2f} ha -> {new_area:.2f} ha")

        await db.commit()

    await engine.dispose()
    print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
