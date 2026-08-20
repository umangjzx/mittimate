"""
Demo data seeder.
Creates demo users, farmers, and fields with synthetic satellite data.
Run: python scripts/seed_demo_data.py

ALL data created by this script is labeled is_demo=True.
It is safe to run multiple times (uses upsert-like logic).
"""
from __future__ import annotations

import asyncio
import json
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User, Farmer, UserRole
from app.models.field import Field, Season
from geoalchemy2.functions import ST_GeomFromGeoJSON


DEMO_FIELDS = [
    {
        "field_name": "Demo Field — Maize Block A",
        "crop": "MAIZE",
        "season": "KHARIF",
        "district": "Nashik",
        "state": "Maharashtra",
        "soil_type": "loam",
        "sowing_date": "2024-06-15",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[73.78, 20.01], [73.79, 20.01], [73.79, 20.00], [73.78, 20.00], [73.78, 20.01]]]
        },
    },
    {
        "field_name": "Demo Field — Sorghum Plot",
        "crop": "SORGHUM",
        "season": "KHARIF",
        "district": "Solapur",
        "state": "Maharashtra",
        "soil_type": "red_soil",
        "sowing_date": "2024-06-20",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[75.90, 17.68], [75.91, 17.68], [75.91, 17.67], [75.90, 17.67], [75.90, 17.68]]]
        },
    },
    {
        "field_name": "Demo Field — Cotton Field",
        "crop": "COTTON",
        "season": "KHARIF",
        "district": "Nagpur",
        "state": "Maharashtra",
        "soil_type": "black_cotton_soil",
        "sowing_date": "2024-06-10",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[79.09, 21.15], [79.10, 21.15], [79.10, 21.14], [79.09, 21.14], [79.09, 21.15]]]
        },
    },
]


async def seed():
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as db:
        # Create demo admin user
        from sqlalchemy import select
        existing = await db.execute(select(User).where(User.email == "demo@crophealth.platform"))
        admin = existing.scalar_one_or_none()

        if not admin:
            admin = User(
                name="Demo Admin",
                email="demo@crophealth.platform",
                hashed_password=get_password_hash("demo1234"),
                role=UserRole.ADMIN,
                is_active=True,
                is_verified=True,
            )
            db.add(admin)
            await db.flush()
            print(f"Created demo admin: demo@crophealth.platform / demo1234")
        else:
            print("Demo admin already exists")

        # Create demo farmer
        existing_farmer = await db.execute(
            select(Farmer).where(Farmer.user_id == admin.id)
        )
        farmer = existing_farmer.scalar_one_or_none()

        if not farmer:
            farmer = Farmer(
                user_id=admin.id,
                district="Nashik",
                state="Maharashtra",
                notes="Demo farmer created by seed script",
            )
            db.add(farmer)
            await db.flush()
            print(f"Created demo farmer: {farmer.id}")

        # Create demo fields
        for f_data in DEMO_FIELDS:
            existing_field = await db.execute(
                select(Field).where(
                    Field.field_name == f_data["field_name"],
                    Field.farmer_id == farmer.id,
                )
            )
            if existing_field.scalar_one_or_none():
                print(f"Field already exists: {f_data['field_name']}")
                continue

            from datetime import date
            geom_json = json.dumps(f_data["geometry"])
            field = Field(
                farmer_id=farmer.id,
                field_name=f_data["field_name"],
                geometry=ST_GeomFromGeoJSON(geom_json),
                crop=f_data["crop"],
                season=Season[f_data["season"]],
                district=f_data["district"],
                state=f_data["state"],
                soil_type=f_data["soil_type"],
                sowing_date=date.fromisoformat(f_data["sowing_date"]),
                is_demo=True,
            )
            db.add(field)
            await db.flush()
            print(f"Created demo field: {f_data['field_name']}")

        await db.commit()

    await engine.dispose()
    print("\nDemo data seeded successfully.")
    print("Login: demo@crophealth.platform / demo1234")


if __name__ == "__main__":
    asyncio.run(seed())
