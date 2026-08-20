"""
Field repository — DB access for Field model with PostGIS geometry handling.
"""
from __future__ import annotations

import json
from typing import List, Optional, Tuple
from uuid import UUID

from geoalchemy2.functions import ST_AsGeoJSON, ST_Area, ST_Centroid, ST_X, ST_Y, ST_GeomFromGeoJSON
from geoalchemy2.shape import to_shape
from sqlalchemy import Select, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.field import Field, FieldStatus
from app.schemas.field import FieldCreate, FieldUpdate


class FieldRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, field_id: UUID) -> Optional[Field]:
        result = await self.db.execute(
            select(Field).where(Field.id == field_id)
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        farmer_id: Optional[UUID] = None,
        district: Optional[str] = None,
        state: Optional[str] = None,
        crop: Optional[str] = None,
        status_filter: Optional[FieldStatus] = None,
        search: Optional[str] = None,
        offset: int = 0,
        limit: int = 20,
        field_ids: Optional[List[UUID]] = None,
    ) -> Tuple[List[Field], int]:
        q = select(Field)
        if farmer_id:
            q = q.where(Field.farmer_id == farmer_id)
        if district:
            q = q.where(Field.district == district)
        if state:
            q = q.where(Field.state == state)
        if crop:
            q = q.where(Field.crop == crop)
        if status_filter:
            q = q.where(Field.status == status_filter)
        if search:
            q = q.where(Field.field_name.ilike(f"%{search}%"))
        if field_ids is not None:
            q = q.where(Field.id.in_(field_ids))

        count_q = select(func.count()).select_from(q.subquery())
        total_result = await self.db.execute(count_q)
        total = total_result.scalar_one()

        q = q.offset(offset).limit(limit).order_by(Field.created_at.desc())
        result = await self.db.execute(q)
        return result.scalars().all(), total

    async def create(self, payload: FieldCreate) -> Field:
        geom_json = json.dumps(payload.geometry.model_dump())

        field = Field(
            farmer_id=payload.farmer_id,
            field_name=payload.field_name,
            geometry=ST_GeomFromGeoJSON(geom_json),
            crop=payload.crop,
            crop_variety=payload.crop_variety,
            sowing_date=payload.sowing_date,
            season=payload.season,
            district=payload.district,
            state=payload.state,
            taluka=payload.taluka,
            village=payload.village,
            soil_type=payload.soil_type,
            soil_texture=payload.soil_texture,
            notes=payload.notes,
        )
        self.db.add(field)
        await self.db.flush()

        # Calculate derived geometry fields
        await self._compute_geometry_derived(field)
        # _compute_geometry_derived only sets area_ha/centroid_lat/centroid_lon
        # on the in-memory object — flush before refresh, or refresh() re-reads
        # the still-NULL DB row and silently discards the values it just set.
        await self.db.flush()
        await self.db.refresh(field)
        return field

    async def _compute_geometry_derived(self, field: Field) -> None:
        """Compute area and centroid from stored geometry."""
        result = await self.db.execute(
            select(
                func.ST_Area(func.ST_Transform(Field.geometry, 32643)) / 10000,  # ha
                func.ST_Y(func.ST_Centroid(Field.geometry)),
                func.ST_X(func.ST_Centroid(Field.geometry)),
            ).where(Field.id == field.id)
        )
        row = result.one_or_none()
        if row:
            field.area_ha = round(row[0], 4) if row[0] else None
            field.centroid_lat = round(row[1], 6) if row[1] else None
            field.centroid_lon = round(row[2], 6) if row[2] else None

    async def update(self, field: Field, payload: FieldUpdate) -> Field:
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(field, key, value)
        await self.db.flush()
        await self.db.refresh(field)
        return field

    async def delete(self, field: Field) -> None:
        await self.db.delete(field)
        await self.db.flush()

    async def list_distinct_districts(self, state: Optional[str] = None) -> List[str]:
        q = (
            select(Field.district)
            .where(Field.district.is_not(None))
            .distinct()
            .order_by(Field.district)
        )
        if state:
            q = q.where(Field.state == state)
        result = await self.db.execute(q)
        return [row[0] for row in result.all()]

    async def get_geometry_as_geojson(self, field_id: UUID) -> Optional[dict]:
        result = await self.db.execute(
            select(func.ST_AsGeoJSON(Field.geometry).cast(__import__("sqlalchemy").String))
            .where(Field.id == field_id)
        )
        geojson_str = result.scalar_one_or_none()
        if geojson_str:
            return json.loads(geojson_str)
        return None
