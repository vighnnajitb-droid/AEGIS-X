"""Unified AI provider abstraction: NVIDIA NIM (OpenAI-compatible), Ollama, and deterministic fallback."""

import asyncio
import json
import re
from typing import Any

import httpx

from app.agents.ollama_client import OllamaAdapter
from app.core.config import get_settings

_CODE_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE)


def redact_secret(text: str, secret: str) -> str:
    """Remove any occurrence of a secret token from error strings or logs."""
    cleaned = str(text or "")
    if secret and secret.strip():
        cleaned = cleaned.replace(secret.strip(), "[REDACTED]")
    return cleaned


def _parse_json_object(raw_text: str) -> dict[str, Any] | None:
    if not raw_text:
        return None
    stripped = _CODE_FENCE_RE.sub("", raw_text).strip()
    try:
        parsed = json.loads(stripped)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(stripped[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
    return None


class NvidiaNimAdapter:
    """OpenAI-compatible NVIDIA NIM client with retries, timeouts, and secret redaction."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = (settings.nvidia_api_key if api_key is None else api_key).strip()
        self.base_url = (settings.nvidia_base_url if base_url is None else base_url).rstrip("/")
        self.model = (settings.nvidia_model if model is None else model).strip()
        self.timeout_seconds = (
            settings.ai_request_timeout_seconds if timeout_seconds is None else timeout_seconds
        )
        self.max_retries = settings.ai_max_retries if max_retries is None else max_retries
        self._transport = transport

    def is_configured(self) -> bool:
        return bool(self.api_key and self.model and self.base_url)

    async def check_health(self, timeout: float | None = None) -> dict[str, Any]:
        """Check NVIDIA NIM configuration and endpoint reachability without exposing credentials."""
        if not self.api_key:
            return {
                "available": False,
                "configured": False,
                "status": "not_configured",
                "configured_model": self.model or None,
                "detail": "NVIDIA_API_KEY is not configured.",
            }
        if not self.model:
            return {
                "available": False,
                "configured": False,
                "status": "not_configured",
                "configured_model": None,
                "detail": "NVIDIA_MODEL is not configured.",
            }

        req_timeout = timeout or min(self.timeout_seconds, 4.0)
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            async with httpx.AsyncClient(
                timeout=req_timeout, transport=self._transport
            ) as client:
                resp = await client.get(f"{self.base_url}/models", headers=headers)
            if resp.status_code in (401, 403):
                return {
                    "available": False,
                    "configured": True,
                    "status": "auth_error",
                    "configured_model": self.model,
                    "detail": "NVIDIA NIM authentication rejected.",
                }
            if resp.status_code == 200:
                return {
                    "available": True,
                    "configured": True,
                    "status": "connected",
                    "configured_model": self.model,
                    "detail": "NVIDIA NIM endpoint reachable (live inference not yet verified).",
                }
            return {
                "available": False,
                "configured": True,
                "status": "unavailable",
                "configured_model": self.model,
                "detail": f"NVIDIA NIM returned HTTP {resp.status_code}.",
            }
        except httpx.TimeoutException:
            return {
                "available": False,
                "configured": True,
                "status": "timeout",
                "configured_model": self.model,
                "detail": "NVIDIA NIM health check timed out.",
            }
        except Exception as exc:
            return {
                "available": False,
                "configured": True,
                "status": "unavailable",
                "configured_model": self.model,
                "detail": redact_secret(f"NVIDIA NIM unreachable: {exc}", self.api_key),
            }

    async def generate_structured_json(
        self,
        system_prompt: str,
        user_prompt: str,
        timeout: float | None = None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Call OpenAI-compatible /chat/completions with bounded retries and strict secret redaction."""
        if not self.is_configured():
            return None, "NVIDIA NIM not configured (requires NVIDIA_API_KEY and NVIDIA_MODEL)."

        req_timeout = timeout or self.timeout_seconds
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": f"{system_prompt} Respond strictly with a JSON object."},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 512,
            "stream": False,
        }

        last_error: str | None = None
        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=req_timeout, transport=self._transport
                ) as client:
                    resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                if resp.status_code in (401, 403):
                    return None, "NVIDIA NIM authentication rejected (invalid credentials)."
                if resp.status_code == 200:
                    data = resp.json()
                    content = (
                        data.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                    )
                    parsed = _parse_json_object(content)
                    if parsed is not None:
                        return parsed, None
                    return None, "NVIDIA NIM returned non-JSON content."
                if resp.status_code in (429, 500, 502, 503, 504):
                    last_error = f"NVIDIA NIM transient HTTP {resp.status_code}."
                else:
                    return None, f"NVIDIA NIM returned HTTP {resp.status_code}."
            except httpx.TimeoutException:
                last_error = "NVIDIA NIM request timed out."
            except Exception as exc:
                last_error = redact_secret(
                    f"NVIDIA NIM request failed: {exc}", self.api_key
                )

            if attempt < self.max_retries:
                await asyncio.sleep(0.05 * (attempt + 1))

        return None, last_error or "NVIDIA NIM inference unavailable."


def select_provider_name() -> str:
    """Select the primary AI provider based on AI_PROVIDER and ENVIRONMENT."""
    settings = get_settings()
    explicit = (settings.ai_provider or "auto").strip().lower()
    if explicit in ("nvidia", "ollama", "deterministic"):
        return explicit
    if settings.environment.lower() == "production":
        return "nvidia"
    return "ollama"


async def get_ai_provider_status(
    nvidia_transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Return accurate, non-sensitive AI provider health status for UI and monitoring."""
    settings = get_settings()
    selected = select_provider_name()
    nvidia = NvidiaNimAdapter(transport=nvidia_transport)
    ollama = OllamaAdapter()

    nvidia_status = await nvidia.check_health() if selected == "nvidia" or nvidia.is_configured() else {
        "available": False,
        "configured": False,
        "status": "not_configured",
        "configured_model": settings.nvidia_model or None,
        "detail": "Not selected in current environment.",
    }
    ollama_status = await ollama.check_health() if selected == "ollama" else {
        "available": False,
        "configured": bool(settings.ollama_base_url),
        "configured_model": settings.ollama_model,
        "installed_models": [],
    }

    if selected == "nvidia" and nvidia_status.get("available"):
        active = "nvidia_nim"
        ui_status = "nvidia_connected"
        label = "NVIDIA NIM connected"
        active_model = settings.nvidia_model
    elif selected == "ollama" and ollama_status.get("available"):
        active = "ollama"
        ui_status = "ollama_connected"
        label = "Ollama connected"
        active_model = settings.ollama_model
    elif selected == "deterministic":
        active = "deterministic_fallback"
        ui_status = "deterministic_fallback"
        label = "Deterministic fallback active"
        active_model = "deterministic-rules"
    elif selected in ("nvidia", "ollama"):
        active = "deterministic_fallback"
        ui_status = "deterministic_fallback"
        label = "Deterministic fallback active"
        active_model = "deterministic-rules"
    else:
        active = "unavailable"
        ui_status = "unavailable"
        label = "AI provider unavailable"
        active_model = None

    return {
        "selected_policy": selected,
        "active_provider": active,
        "status": ui_status,
        "label": label,
        "active_model": active_model,
        "external_data_policy": (
            "authorized"
            if settings.allow_external_ai_data_transmission
            else "metadata_only"
        ),
        "providers": {
            "nvidia": nvidia_status,
            "ollama": ollama_status,
            "deterministic": {"available": True, "status": "ready"},
        },
    }
