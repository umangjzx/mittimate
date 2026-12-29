"""
Farmer profile creation and alert access rules, without a database.
"""
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.api.v1.endpoints import alerts, farmers
from app.models.user import Farmer, User, UserRole
from app.repositories.user_repo import UserRepository


def make_db(*results):
    db = MagicMock(flush=AsyncMock(), refresh=AsyncMock())
    db.execute = AsyncMock(side_effect=results)
    return db


def make_user(role, farmer=None):
    return SimpleNamespace(role=role, farmer=farmer)


async def create(role):
    return await UserRepository(make_db()).create(
        name="A", email="a@example.com", hashed_password="x", role=role
    )


async def test_new_farmer_gets_a_profile():
    assert isinstance((await create(UserRole.FARMER)).farmer, Farmer)


@pytest.mark.parametrize("role", [r for r in UserRole if r != UserRole.FARMER])
async def test_other_roles_get_no_profile(role):
    assert (await create(role)).farmer is None


async def test_changing_role_to_farmer_adds_a_profile_once():
    repo = UserRepository(make_db())
    user = User(name="A", email="a@example.com", role=UserRole.VIEWER)
    await repo.update(user, {"role": UserRole.FARMER})
    profile = user.farmer
    assert isinstance(profile, Farmer)
    await repo.update(user, {"name": "B"})
    assert user.farmer is profile


async def test_farmer_cannot_mark_an_alert_outside_their_fields():
    own_field = uuid.uuid4()
    fields = MagicMock()
    fields.all.return_value = [(own_field,)]
    no_alert = MagicMock()
    no_alert.scalar_one_or_none.return_value = None
    db = make_db(fields, no_alert)
    farmer = make_user(UserRole.FARMER, SimpleNamespace(id=uuid.uuid4()))

    with pytest.raises(HTTPException) as exc:
        await alerts.mark_read(uuid.uuid4(), current_user=farmer, db=db)

    assert exc.value.status_code == 404
    params = db.execute.await_args_list[-1].args[0].compile().params
    assert [own_field] in params.values()  # the lookup is limited to own fields


async def test_only_viewers_are_refused_alert_changes():
    for role in UserRole:
        user = make_user(role)
        if role == UserRole.VIEWER:
            with pytest.raises(HTTPException) as exc:
                await alerts.require_alert_writer(current_user=user)
            assert exc.value.status_code == 403
        else:
            assert await alerts.require_alert_writer(current_user=user) is user


async def test_farmer_lookup_is_limited_to_roles_that_create_fields():
    allowed = {UserRole.ADMIN, UserRole.AGRONOMIST, UserRole.FIELD_OFFICER}
    route = next(r for r in farmers.router.routes if r.path == "/farmers")
    guard = next(d.call for d in route.dependant.dependencies if d.name == "current_user")
    for role in UserRole:
        user = make_user(role)
        if role in allowed:
            assert await guard(current_user=user) is user
        else:
            with pytest.raises(HTTPException) as exc:
                await guard(current_user=user)
            assert exc.value.status_code == 403
