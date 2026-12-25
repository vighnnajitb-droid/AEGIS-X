"""Environment configuration and security tests."""

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_settings_parses_comma_separated_cors() -> None:
    cfg = Settings(cors_origins="http://localhost:5173,https://aegis.local")
    assert cfg.cors_origins == ["http://localhost:5173", "https://aegis.local"]


def test_osint_key_status_never_exposes_secret_values() -> None:
    cfg = Settings(virustotal_api_key="super-secret-vt-key", shodan_api_key="")
    status = cfg.osint_key_status()
    assert status["virustotal"] is True
    assert status["shodan"] is False
    assert "super-secret-vt-key" not in str(status)


def test_password_hashing_and_jwt_roundtrip() -> None:
    hashed = hash_password("Investigator!2026")
    assert verify_password("Investigator!2026", hashed) is True
    assert verify_password("wrong-password", hashed) is False

    token = create_access_token(subject="user-123", role="lead_investigator")
    claims = decode_access_token(token)
    assert claims["sub"] == "user-123"
    assert claims["role"] == "lead_investigator"
