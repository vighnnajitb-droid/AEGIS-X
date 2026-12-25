"""Render deployment and production security hardening tests."""

import httpx
import pytest

from app.core.config import (
    Settings,
    get_settings,
    normalize_async_database_url,
    normalize_sync_database_url,
)


def test_render_postgres_url_normalization() -> None:
    assert (
        normalize_async_database_url("postgres://u:p@host:5432/db")
        == "postgresql+asyncpg://u:p@host:5432/db"
    )
    assert (
        normalize_async_database_url("postgresql://u:p@host:5432/db")
        == "postgresql+asyncpg://u:p@host:5432/db"
    )
    assert (
        normalize_sync_database_url("postgres://u:p@host:5432/db")
        == "postgresql+psycopg://u:p@host:5432/db"
    )
    assert (
        normalize_sync_database_url("postgresql+asyncpg://u:p@host:5432/db")
        == "postgresql+psycopg://u:p@host:5432/db"
    )


def test_production_security_validation_blocks_unsafe_defaults() -> None:
    # Weak JWT default blocked
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        Settings(
            environment="production",
            jwt_secret_key="dev-only-insecure-change-before-production",
            database_url="postgresql://u:p@host:5432/db",
        ).validate_production_security()

    # Wildcard CORS blocked
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        Settings(
            environment="production",
            jwt_secret_key="a" * 48,
            cors_origins=["*"],
            database_url="postgresql://u:p@host:5432/db",
        ).validate_production_security()

    # SQLite blocked in production
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        Settings(
            environment="production",
            jwt_secret_key="a" * 48,
            cors_origins=["https://aegis-x-frontend.onrender.com"],
            database_url="sqlite+aiosqlite:///./aegis_x_dev.db",
        ).validate_production_security()

    # Valid production config passes
    Settings(
        environment="production",
        jwt_secret_key="a" * 48,
        cors_origins=["https://aegis-x-frontend.onrender.com"],
        database_url="postgres://u:p@host:5432/db",
    ).validate_production_security()


def test_safe_defaults_for_inspection_and_registration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ALLOW_PUBLIC_REGISTRATION", raising=False)
    monkeypatch.delenv("WEBSITE_INSPECTION_ENABLED", raising=False)
    cfg = Settings(_env_file=None)
    assert cfg.website_inspection_enabled is False
    assert cfg.allow_public_registration is False


@pytest.mark.asyncio
async def test_public_registration_disabled_and_role_escalation_blocked(
    api_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "false")
    get_settings.cache_clear()
    try:
        resp = await api_client.post(
            "/api/v1/auth/register",
            json={
                "email": "blocked@aegis.local",
                "full_name": "Blocked User",
                "password": "StrongPassword!123",
                "role": "analyst",
            },
        )
        assert resp.status_code == 403
        assert "disabled" in resp.json()["error"]["message"].lower()

        monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "true")
        monkeypatch.setenv("ENVIRONMENT", "production")
        get_settings.cache_clear()
        esc = await api_client.post(
            "/api/v1/auth/register",
            json={
                "email": "escalate@aegis.local",
                "full_name": "Escalate User",
                "password": "StrongPassword!123",
                "role": "lead_investigator",
            },
        )
        assert esc.status_code == 403
        assert "privileged" in esc.json()["error"]["message"].lower()
    finally:
        monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "true")
        monkeypatch.setenv("ENVIRONMENT", "test")
        get_settings.cache_clear()
