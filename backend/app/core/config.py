"""Environment-driven application configuration for AEGIS-X."""

from functools import lru_cache
import json
from typing import List
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_JWT_DEFAULTS = {
    "",
    "dev-only-insecure-change-before-production",
    "CHANGE_ME_USE_A_LONG_RANDOM_SECRET_IN_PRODUCTION",
}


def normalize_async_database_url(url: str) -> str:
    """Convert Render/Heroku postgres:// or postgresql:// URLs to postgresql+asyncpg://."""
    raw = (url or "").strip()
    if raw.startswith("postgres://"):
        return "postgresql+asyncpg://" + raw[len("postgres://") :]
    if raw.startswith("postgresql://"):
        return "postgresql+asyncpg://" + raw[len("postgresql://") :]
    return raw


def normalize_sync_database_url(url: str) -> str:
    """Convert postgres://, postgresql://, or postgresql+asyncpg:// URLs to postgresql+psycopg://."""
    raw = (url or "").strip()
    if raw.startswith("postgres://"):
        return "postgresql+psycopg://" + raw[len("postgres://") :]
    if raw.startswith("postgresql+asyncpg://"):
        return "postgresql+psycopg://" + raw[len("postgresql+asyncpg://") :]
    if raw.startswith("postgresql://"):
        return "postgresql+psycopg://" + raw[len("postgresql://") :]
    return raw


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Core Application
    app_name: str = "AEGIS-X"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    cors_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # Security & Registration
    jwt_secret_key: str = "dev-only-insecure-change-before-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    allow_public_registration: bool = False

    # Primary Database (Render PostgreSQL in production; SQLite fallback for local dev/tests)
    database_url: str = "sqlite+aiosqlite:///./aegis_x_dev.db"
    database_sync_url: str = ""

    # Optional Graph & Vector Stores
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = ""

    chroma_host: str = "localhost"
    chroma_port: int = 8001
    chroma_persist_dir: str = "./data/chromadb"

    # Optional Cache & Task Queue
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # AI Inference Providers (Production: NVIDIA NIM | Local Dev: Ollama | Fallback: Deterministic)
    ai_provider: str = "auto"  # auto | nvidia | ollama | deterministic
    nvidia_api_key: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_model: str = ""
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    ai_request_timeout_seconds: float = 15.0
    ai_max_retries: int = 2
    allow_external_ai_data_transmission: bool = False

    # File Upload Security (Phase 1)
    upload_storage_dir: str = "./data/uploads"
    max_upload_size_mb: int = 10

    # Website & Evidence Security (Phase 2)
    website_inspection_enabled: bool = False
    website_inspection_timeout_seconds: float = 5.0
    website_inspection_max_bytes: int = 524_288
    website_inspection_max_redirects: int = 3
    website_inspection_rate_limit_per_minute: int = 10
    evidence_storage_dir: str = "./data/evidence"

    # External Threat Intelligence Keys (Server-side only)
    virustotal_api_key: str = ""
    abuseipdb_api_key: str = ""
    otx_api_key: str = ""
    shodan_api_key: str = ""
    google_safe_browsing_api_key: str = ""

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> List[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                return json.loads(stripped)
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list):
            return value
        return ["http://localhost:5173"]

    def effective_async_database_url(self) -> str:
        """Return async SQLAlchemy database URL normalized for PostgreSQL or SQLite."""
        return normalize_async_database_url(self.database_url)

    def effective_sync_database_url(self) -> str:
        """Return sync Alembic database URL derived from DATABASE_SYNC_URL or DATABASE_URL."""
        if self.database_sync_url.strip():
            return normalize_sync_database_url(self.database_sync_url)
        raw = self.database_url.strip()
        if raw.startswith("sqlite+aiosqlite:///"):
            return "sqlite:///" + raw[len("sqlite+aiosqlite:///") :]
        return normalize_sync_database_url(raw)

    def validate_production_security(self) -> None:
        """Fail fast when insecure development defaults are used in production."""
        if self.environment.lower() != "production":
            return
        if (
            self.jwt_secret_key.strip() in _INSECURE_JWT_DEFAULTS
            or len(self.jwt_secret_key.strip()) < 32
        ):
            raise RuntimeError(
                "Production startup blocked: JWT_SECRET_KEY must be set to a strong "
                "random value (at least 32 characters)."
            )
        if "*" in self.cors_origins:
            raise RuntimeError(
                "Production startup blocked: CORS_ORIGINS must not contain wildcard '*'."
            )
        if self.database_url.startswith("sqlite"):
            raise RuntimeError(
                "Production startup blocked: DATABASE_URL must point to PostgreSQL, not SQLite."
            )

    def osint_key_status(self) -> dict[str, bool]:
        """Return non-sensitive boolean configuration status for OSINT API keys."""
        return {
            "virustotal": bool(self.virustotal_api_key.strip()),
            "abuseipdb": bool(self.abuseipdb_api_key.strip()),
            "otx": bool(self.otx_api_key.strip()),
            "shodan": bool(self.shodan_api_key.strip()),
            "google_safe_browsing": bool(self.google_safe_browsing_api_key.strip()),
        }


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
