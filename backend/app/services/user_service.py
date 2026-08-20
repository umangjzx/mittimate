"""
User administration service — list, read, and update platform users.
"""
from __future__ import annotations

import math
from typing import Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash
from app.models.user import User, UserRole
from app.repositories.user_repo import UserRepository
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserCreate, UserRead, UserUpdate


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = UserRepository(db)

    async def list_users(
        self,
        page: int,
        page_size: int,
        role: Optional[UserRole] = None,
        is_active: Optional[bool] = None,
        search: Optional[str] = None,
    ) -> PaginatedResponse[UserRead]:
        offset = (page - 1) * page_size
        users, total = await self.repo.list_paginated(
            offset=offset,
            limit=page_size,
            role=role,
            is_active=is_active,
            search=search,
        )
        pages = math.ceil(total / page_size) if page_size > 0 else 1
        return PaginatedResponse(
            items=[UserRead.model_validate(u) for u in users],
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
        )

    async def create_user(self, payload: UserCreate) -> UserRead:
        existing = await self.repo.get_by_email(payload.email)
        if existing:
            raise HTTPException(
                status_code=409, detail="A user with this email already exists."
            )
        hashed = get_password_hash(payload.password)
        user = await self.repo.create(
            name=payload.name,
            email=payload.email,
            phone=payload.phone,
            hashed_password=hashed,
            role=payload.role,
        )
        return UserRead.model_validate(user)

    async def get_user(self, user_id: UUID) -> UserRead:
        user = await self.repo.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")
        return UserRead.model_validate(user)

    async def update_user(
        self, user_id: UUID, payload: UserUpdate, current_user: User
    ) -> UserRead:
        user = await self.repo.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")

        updates = payload.model_dump(exclude_unset=True)

        if user.id == current_user.id:
            if updates.get("is_active") is False:
                raise HTTPException(
                    status_code=400,
                    detail="Cannot deactivate your own account.",
                )
            if "role" in updates and updates["role"] != UserRole.ADMIN:
                raise HTTPException(
                    status_code=400,
                    detail="Cannot demote your own account away from ADMIN.",
                )

        updated = await self.repo.update(user, updates)
        return UserRead.model_validate(updated)
