"""Local Ollama LLM adapter with health checks, timeouts, and deterministic fallback."""

import json
from typing import Any

import httpx

from app.core.config import get_settings


class OllamaAdapter:
    """Safe, optional adapter for local Ollama inference."""

    def __init__(self, base_url: str | None = None, model: str | None = None) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_model

    async def check_health(self, timeout: float = 0.6) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                if resp.status_code == 200:
                    data = resp.json()
                    models = [m.get("name", "") for m in data.get("models", [])]
                    return {
                        "available": True,
                        "base_url": self.base_url,
                        "configured_model": self.model,
                        "installed_models": models,
                    }
        except Exception:
            pass
        return {
            "available": False,
            "base_url": self.base_url,
            "configured_model": self.model,
            "installed_models": [],
        }

    async def generate_structured_json(
        self,
        system_prompt: str,
        user_prompt: str,
        timeout: float = 8.0,
    ) -> dict[str, Any] | None:
        """Attempt structured JSON generation via Ollama; return None on any failure."""
        payload = {
            "model": self.model,
            "prompt": f"{system_prompt}\n\n{user_prompt}\n\nRespond strictly with a JSON object.",
            "stream": False,
            "format": "json",
        }
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(f"{self.base_url}/api/generate", json=payload)
                if resp.status_code != 200:
                    return None
                raw = resp.json().get("response", "")
                parsed = json.loads(raw)
                return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None
