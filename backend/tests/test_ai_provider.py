"""Tests for NVIDIA NIM adapter, provider selection, timeouts, retries, fallback, and secret redaction."""

import httpx
import pytest

from app.agents.provider import (
    NvidiaNimAdapter,
    get_ai_provider_status,
    redact_secret,
    select_provider_name,
)
from app.core.config import get_settings


def test_secret_redaction_strips_api_key() -> None:
    secret = "nvapi-SUPER-SECRET-TOKEN-12345"
    msg = f"Connection failed using header Bearer {secret}"
    redacted = redact_secret(msg, secret)
    assert secret not in redacted
    assert "[REDACTED]" in redacted


def test_provider_selection_policy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_PROVIDER", "auto")
    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()
    assert select_provider_name() == "nvidia"

    monkeypatch.setenv("ENVIRONMENT", "development")
    get_settings.cache_clear()
    assert select_provider_name() == "ollama"

    monkeypatch.setenv("AI_PROVIDER", "deterministic")
    get_settings.cache_clear()
    assert select_provider_name() == "deterministic"

    monkeypatch.setenv("AI_PROVIDER", "auto")
    monkeypatch.setenv("ENVIRONMENT", "test")
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_nvidia_successful_mocked_inference() -> None:
    def _ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer nvapi-test-key"
        assert request.url.path.endswith("/chat/completions")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '```json\n{"summary": "Unverified observation from NIM."}\n```'
                        }
                    }
                ]
            },
        )

    adapter = NvidiaNimAdapter(
        api_key="nvapi-test-key",
        model="configured-account-model",
        max_retries=1,
        transport=httpx.MockTransport(_ok_handler),
    )
    parsed, err = await adapter.generate_structured_json("sys", "usr")
    assert err is None
    assert parsed == {"summary": "Unverified observation from NIM."}


@pytest.mark.asyncio
async def test_nvidia_invalid_credentials_and_timeout_redaction() -> None:
    secret = "nvapi-TOP-SECRET-KEY-999"

    def _auth_fail(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": f"Invalid key {secret}"})

    auth_adapter = NvidiaNimAdapter(
        api_key=secret,
        model="configured-account-model",
        max_retries=2,
        transport=httpx.MockTransport(_auth_fail),
    )
    health = await auth_adapter.check_health()
    assert health["status"] == "auth_error"
    assert secret not in str(health)

    parsed, err = await auth_adapter.generate_structured_json("sys", "usr")
    assert parsed is None
    assert err is not None
    assert "authentication" in err.lower()
    assert secret not in err

    attempts = 0

    def _timeout_handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout(f"timeout with {secret}")

    timeout_adapter = NvidiaNimAdapter(
        api_key=secret,
        model="configured-account-model",
        max_retries=1,
        transport=httpx.MockTransport(_timeout_handler),
    )
    parsed_t, err_t = await timeout_adapter.generate_structured_json("sys", "usr")
    assert parsed_t is None
    assert attempts == 2  # initial + 1 retry
    assert err_t is not None
    assert "timed out" in err_t.lower()
    assert secret not in err_t


@pytest.mark.asyncio
async def test_provider_status_endpoint_never_leaks_secret(
    api_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "nvapi-NEVER-EXPOSE-ME-777"
    monkeypatch.setenv("NVIDIA_API_KEY", secret)
    monkeypatch.setenv("NVIDIA_MODEL", "account-model")
    monkeypatch.setenv("AI_PROVIDER", "deterministic")
    get_settings.cache_clear()
    try:
        resp = await api_client.get("/api/v1/agents/provider/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "deterministic_fallback"
        assert body["label"] == "Deterministic fallback active"
        assert secret not in resp.text

        # Mocked connected NVIDIA status
        monkeypatch.setenv("AI_PROVIDER", "nvidia")
        get_settings.cache_clear()
        mock_ok = httpx.MockTransport(lambda req: httpx.Response(200, json={"data": []}))
        st = await get_ai_provider_status(nvidia_transport=mock_ok)
        assert st["status"] == "nvidia_connected"
        assert st["label"] == "NVIDIA NIM connected"
        assert secret not in str(st)
    finally:
        monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
        monkeypatch.delenv("NVIDIA_MODEL", raising=False)
        monkeypatch.setenv("AI_PROVIDER", "auto")
        get_settings.cache_clear()
