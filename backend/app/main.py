"""FastAPI application entry point for AEGIS-X."""

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth_router import router as auth_v1_router
from app.api.v1.phase1_router import router as phase1_v1_router
from app.api.v1.phase2_router import router as phase2_v1_router
from app.api.v1.phases3_8_router import router as phases3_8_v1_router
from app.api.v1.router import router as api_v1_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.database.base import Base
from app.database.session import get_engine
import app.models  # noqa: F401 - ensure all ORM models are registered

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize logging and ensure schema tables exist in development."""
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.validate_production_security()
    logger.info("Starting %s v%s (%s)", settings.app_name, settings.app_version, settings.environment)

    if settings.environment in {"development", "test"}:
        engine = get_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title="AEGIS-X API",
        description=(
            "Agentic Cyber Investigation & Digital Intelligence Ecosystem — "
            "Phase 0 Foundation API"
        ),
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    application.include_router(auth_v1_router, prefix=settings.api_v1_prefix)
    application.include_router(phase1_v1_router, prefix=settings.api_v1_prefix)
    application.include_router(phase2_v1_router, prefix=settings.api_v1_prefix)
    application.include_router(phases3_8_v1_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
