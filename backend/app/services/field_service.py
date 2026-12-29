"""
Field service — business logic for field management.
"""
from __future__ import annotations

import json
import math
from typing import Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole
from app.repositories.field_repo import FieldRepository
from app.schemas.common import PaginatedResponse
from app.schemas.field import FieldCreate, FieldGeoJSON, FieldRead, FieldSummary, FieldUpdate


def _field_to_read(field, geojson: Optional[dict]) -> FieldRead:
    """
    Build a FieldRead from an ORM Field row + pre-converted GeoJSON geometry.

    FieldRead.model_validate(field) cannot be used directly: field.geometry
    is a raw geoalchemy2 WKBElement, and pydantic validates every declared
    attribute (including geometry) during model_validate, raising before a
    subsequent `result.geometry = geojson` override ever runs. Building the
    dict explicitly keeps the raw geometry column out of pydantic entirely.
    """
    return FieldRead(
        id=field.id,
        farmer_id=field.farmer_id,
        field_name=field.field_name,
        geometry=geojson,
        area_ha=field.area_ha,
        centroid_lat=field.centroid_lat,
        centroid_lon=field.centroid_lon,
        crop=field.crop,
        crop_variety=field.crop_variety,
        sowing_date=field.sowing_date,
        season=field.season,
        district=field.district,
        state=field.state,
        taluka=field.taluka,
        village=field.village,
        soil_type=field.soil_type,
        status=field.status,
        is_demo=field.is_demo,
        created_at=field.created_at,
        updated_at=field.updated_at,
    )


# Matches no field: a farmer without a profile must see nothing, not everything.
NO_FARMER = UUID(int=0)


def _farmer_scope(user: User) -> Optional[UUID]:
    """Farmer id to restrict queries to; None (no restriction) for staff roles."""
    if user.role != UserRole.FARMER:
        return None
    return user.farmer.id if user.farmer else NO_FARMER


class FieldService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = FieldRepository(db)

    async def get_field_authorized(self, field_id: UUID, user: User):
        """Retrieve a field, enforcing per-farmer isolation for FARMER role."""
        field = await self.repo.get_by_id(field_id)
        if not field:
            raise HTTPException(status_code=404, detail="Field not found.")

        if user.role == UserRole.FARMER:
            # Farmers can only access their own fields
            if not user.farmer or field.farmer_id != user.farmer.id:
                raise HTTPException(status_code=403, detail="Access denied.")

        return field

    async def get_field_read(self, field_id: UUID, user: User) -> FieldRead:
        """Retrieve a field for API response, with geometry as GeoJSON."""
        field = await self.get_field_authorized(field_id, user)
        geojson = await self.repo.get_geometry_as_geojson(field_id)
        return _field_to_read(field, geojson)

    async def list_fields(
        self,
        user: User,
        page: int,
        page_size: int,
        district: Optional[str] = None,
        state: Optional[str] = None,
        crop: Optional[str] = None,
        stress_class: Optional[str] = None,
        search: Optional[str] = None,
    ) -> PaginatedResponse[FieldSummary]:
        from app.repositories.prediction_repo import PredictionRepository

        farmer_id = _farmer_scope(user)

        pred_repo = PredictionRepository(self.db)
        field_id_filter = None
        if stress_class:
            field_id_filter = await pred_repo.get_field_ids_by_latest_stress_class(
                stress_class.upper()
            )

        offset = (page - 1) * page_size
        fields, total = await self.repo.list_for_user(
            farmer_id=farmer_id,
            district=district,
            state=state,
            crop=crop,
            offset=offset,
            limit=page_size,
            search=search,
            field_ids=field_id_filter,
        )

        latest_by_field = await pred_repo.get_latest_per_field([f.id for f in fields]) if fields else {}

        summaries = []
        for f in fields:
            summary = FieldSummary.model_validate(f)
            pred = latest_by_field.get(f.id)
            if pred:
                summary.latest_health_score = pred.health_score
                summary.latest_stress_class = pred.stress_class.value
                summary.latest_prediction_date = pred.prediction_date
            summaries.append(summary)

        pages = math.ceil(total / page_size) if page_size > 0 else 1

        return PaginatedResponse(
            items=summaries,
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
        )

    async def create_field(self, payload: FieldCreate, created_by: User):
        field = await self.repo.create(payload)
        geojson = await self.repo.get_geometry_as_geojson(field.id)
        return _field_to_read(field, geojson)

    async def update_field(self, field_id: UUID, payload: FieldUpdate, user: User):
        field = await self.repo.get_by_id(field_id)
        if not field:
            raise HTTPException(status_code=404, detail="Field not found.")
        updated = await self.repo.update(field, payload)
        geojson = await self.repo.get_geometry_as_geojson(field_id)
        return _field_to_read(updated, geojson)

    async def delete_field(self, field_id: UUID, user: User) -> None:
        field = await self.repo.get_by_id(field_id)
        if not field:
            raise HTTPException(status_code=404, detail="Field not found.")
        await self.repo.delete(field)

    async def get_fields_geojson(
        self,
        user: User,
        district: Optional[str] = None,
        state: Optional[str] = None,
        crop: Optional[str] = None,
        stress_class: Optional[str] = None,
    ) -> FieldGeoJSON:
        from app.repositories.prediction_repo import PredictionRepository

        farmer_id = _farmer_scope(user)

        pred_repo = PredictionRepository(self.db)
        field_id_filter = None
        if stress_class:
            field_id_filter = await pred_repo.get_field_ids_by_latest_stress_class(
                stress_class.upper()
            )

        fields, _ = await self.repo.list_for_user(
            farmer_id=farmer_id,
            district=district,
            state=state,
            crop=crop,
            limit=10000,  # GeoJSON for map — paginate differently
            field_ids=field_id_filter,
        )

        latest_by_field = await pred_repo.get_latest_per_field([f.id for f in fields]) if fields else {}

        features = []
        for field in fields:
            geojson = await self.repo.get_geometry_as_geojson(field.id)
            if geojson:
                pred = latest_by_field.get(field.id)
                features.append({
                    "type": "Feature",
                    "geometry": geojson,
                    "properties": {
                        "id": str(field.id),
                        "field_name": field.field_name,
                        "crop": field.crop,
                        "area_ha": field.area_ha,
                        "district": field.district,
                        "status": field.status.value,
                        "is_demo": field.is_demo,
                        "latest_stress_class": pred.stress_class.value if pred else "NO_DATA",
                        "latest_health_score": pred.health_score if pred else None,
                    },
                })

        return FieldGeoJSON(features=features)
