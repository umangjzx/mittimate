"""
API v1 router — aggregates all endpoint routers.
"""
from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.fields import router as fields_router
from app.api.v1.endpoints.districts import router as districts_router
from app.api.v1.endpoints.jobs import router as jobs_router
from app.api.v1.endpoints.system import router as system_router
from app.api.v1.endpoints.alerts import router as alerts_router
from app.api.v1.endpoints.users import router as users_router
from app.api.v1.endpoints.farmers import router as farmers_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(fields_router)
api_router.include_router(districts_router)
api_router.include_router(jobs_router)
api_router.include_router(system_router)
api_router.include_router(alerts_router)
api_router.include_router(users_router)
api_router.include_router(farmers_router)
