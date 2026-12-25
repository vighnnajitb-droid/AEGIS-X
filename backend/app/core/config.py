"""Environment-driven application configuration for AEGIS-X."""

from functools import lru_cache
from typing import List
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    debug: bool = True
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    cors_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # Security
    jwt_secret_key: str = "dev-only-insecure-change-before-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Primary Database (PostgreSQL by default; SQLite fallback supported for local tests)
    database_url: str = "sqlite+aiosqlite:///./aegis_x_dev.db"
    database_sync_url: str = "sqlite:///./aegis_x_dev.db"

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

    # Optional Local LLM (Ollama)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    # File Upload Security (Phase 1)
    upload_storage_dir: str = "./data/uploads"
    max_upload_size_mb: int = 10

    # Website & Evidence Security (Phase 2)
    # Website inspection is DISABLED by default until explicitly enabled.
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
                import json

                return json.loads(stripped)
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list):
            return value
        return ["http://localhost:5173"]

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
