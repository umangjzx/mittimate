"""
Pytest configuration and shared fixtures.
"""
import os
import pytest

# Use a test database — never touch production
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://cropuser:croppass@localhost:5432/crophealth_test")
os.environ.setdefault("DATABASE_SYNC_URL", "postgresql://cropuser:croppass@localhost:5432/crophealth_test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("DEMO_MODE", "true")
os.environ.setdefault("GEE_USE_DEMO_MODE", "true")
os.environ.setdefault("ML_USE_DEMO_PREDICTIONS", "true")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")  # test DB slot


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"
