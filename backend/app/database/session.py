"""Async SQLAlchemy engine, session factory, and health check helper."""

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Lazily create and return the async SQLAlchemy engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        connect_args = (
            {"check_same_thread": False}
            if settings.effective_async_database_url().startswith("sqlite")
            else {}
        )
        _engine = create_async_engine(
            settings.effective_async_database_url(),
            echo=False,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the async session maker bound to the current engine."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _session_factory


def reset_engine() -> None:
    """Reset cached engine/session factory (useful in tests)."""
    global _engine, _session_factory
    _engine = None
    _session_factory = None


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def check_database_health() -> dict[str, str]:
    """Execute a lightweight query to verify real database connectivity."""
    settings = get_settings()
    dialect = "postgresql" if "postgresql" in settings.database_url else "sqlite"
    try:
        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "connected", "dialect": dialect, "source": "real"}
    except Exception as exc:
        logger.warning("Database connectivity check failed: %s", exc)
        return {
            "status": "unavailable",
            "dialect": dialect,
            "source": "real",
            "detail": str(exc),
        }
