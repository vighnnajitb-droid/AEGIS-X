"""Shared pytest fixtures for AEGIS-X backend test suite."""

from collections.abc import AsyncGenerator, Generator
import os
from pathlib import Path
import tempfile

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import create_engine

# Configure isolated test environment before importing app modules
_TEST_DB_FILE = Path(tempfile.gettempdir()) / "aegis_x_pytest.db"
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_PUBLIC_REGISTRATION"] = "true"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DB_FILE.as_posix()}"
os.environ["DATABASE_SYNC_URL"] = f"sqlite:///{_TEST_DB_FILE.as_posix()}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-do-not-use-in-prod"

from app.core.config import get_settings
from app.database.base import Base
from app.database.session import reset_engine
from app.main import create_app


@pytest.fixture(scope="session", autouse=True)
def setup_test_database() -> Generator[None, None, None]:
    """Create all ORM tables synchronously in the isolated test database."""
    get_settings.cache_clear()
    reset_engine()
    sync_engine = create_engine(os.environ["DATABASE_SYNC_URL"])
    Base.metadata.drop_all(bind=sync_engine)
    Base.metadata.create_all(bind=sync_engine)
    sync_engine.dispose()
    yield
    from app.database.session import _engine
    if _engine is not None:
        _engine.sync_engine.dispose()
    reset_engine()
    if _TEST_DB_FILE.exists():
        try:
            _TEST_DB_FILE.unlink(missing_ok=True)
        except PermissionError:
            pass


@pytest_asyncio.fixture
async def api_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """Return an async HTTPX client bound to the FastAPI ASGI app."""
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
