"""
User repository — all DB access for the User model.
"""
from __future__ import annotations

from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.models.user import Farmer, User, UserRole


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, user_id: str | UUID) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        name: str,
        email: str,
        hashed_password: str,
        role: UserRole = UserRole.VIEWER,
        phone: Optional[str] = None,
    ) -> User:
        user = User(
            name=name,
            email=email,
            hashed_password=hashed_password,
            role=role,
            phone=phone,
            # Fields and alerts are linked through this profile
            farmer=Farmer() if role == UserRole.FARMER else None,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def list_paginated(
        self,
        offset: int = 0,
        limit: int = 20,
        role: Optional[UserRole] = None,
        is_active: Optional[bool] = None,
        search: Optional[str] = None,
    ) -> Tuple[List[User], int]:
        q = select(User)
        if role:
            q = q.where(User.role == role)
        if is_active is not None:
            q = q.where(User.is_active == is_active)
        if search:
            pattern = f"%{search}%"
            q = q.where(User.name.ilike(pattern) | User.email.ilike(pattern))

        count_q = select(func.count()).select_from(q.subquery())
        total = (await self.db.execute(count_q)).scalar_one()

        q = q.order_by(User.created_at.desc()).offset(offset).limit(limit)
        result = await self.db.execute(q)
        return list(result.scalars().all()), total

    async def list_farmers(
        self,
        include_user_id: UUID,
        offset: int = 0,
        limit: int = 20,
        search: Optional[str] = None,
    ) -> Tuple[List[Farmer], int]:
        """Active farmers, plus include_user_id's own profile if they have one."""
        q = (
            select(Farmer)
            .join(User, User.id == Farmer.user_id)
            .where(
                User.is_active.is_(True),
                or_(User.role == UserRole.FARMER, User.id == include_user_id),
            )
        )
        if search:
            q = q.where(
                User.name.icontains(search, autoescape=True)
                | User.email.icontains(search, autoescape=True)
            )
        total = (
            await self.db.execute(select(func.count()).select_from(q.subquery()))
        ).scalar_one()
        q = (
            q.options(contains_eager(Farmer.user))
            .order_by(User.name, User.email)
            .offset(offset)
            .limit(limit)
        )
        return list((await self.db.execute(q)).scalars().all()), total

    async def update(self, user: User, payload: dict) -> User:
        for key, value in payload.items():
            setattr(user, key, value)
        if user.role == UserRole.FARMER and user.farmer is None:
            user.farmer = Farmer()
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def set_active(self, user: User, is_active: bool) -> User:
        user.is_active = is_active
        await self.db.flush()
        await self.db.refresh(user)
        return user
