"""
Farmer lookup for staff.

GET /api/v1/farmers — search farmers a field can be created for
"""
from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_officer_or_above
from app.core.database import get_db
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.schemas.common import PaginatedResponse
from app.schemas.user import FarmerOption

router = APIRouter(prefix="/farmers", tags=["Farmers"])


@router.get("", response_model=PaginatedResponse[FarmerOption])
async def list_farmers(
    search: Optional[str] = Query(None, max_length=255, description="Name or email"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(require_officer_or_above),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[FarmerOption]:
    """Same roles as POST /fields, which needs the farmer_id returned here."""
    farmers, total = await UserRepository(db).list_farmers(
        include_user_id=current_user.id,
        offset=(page - 1) * page_size,
        limit=page_size,
        search=(search or "").strip() or None,
    )
    return PaginatedResponse(
        items=[
            FarmerOption(
                farmer_id=f.id, name=f.user.name, email=f.user.email, district=f.district
            )
            for f in farmers
        ],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size),
    )
