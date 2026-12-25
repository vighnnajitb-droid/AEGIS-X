"""API integration tests for Phase 0 /api/v1 endpoints."""

import httpx
import pytest


@pytest.mark.asyncio
async def test_health_endpoint(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["database_status"] == "connected"


@pytest.mark.asyncio
async def test_system_status_endpoint(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.get("/api/v1/system/status")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["services"]) >= 5
    assert "virustotal" in body["osint_providers_configured"]


@pytest.mark.asyncio
async def test_agents_endpoint_lists_six_agents(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.get("/api/v1/agents")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 6
    assert body["mode"] == "demonstration"
    roles = {agent["role"] for agent in body["agents"]}
    assert roles == {
        "patrol",
        "intelligence",
        "investigation",
        "correlation",
        "risk",
        "response",
    }


@pytest.mark.asyncio
async def test_dashboard_overview_endpoint(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.get("/api/v1/dashboard/overview")
    assert resp.status_code == 200
    body = resp.json()
    assert body["registered_agents"] == 6
    assert len(body["modules"]) == 20
    assert body["database_counts"]["source"] == "real"


@pytest.mark.asyncio
async def test_agent_demo_run_and_validation_error(api_client: httpx.AsyncClient) -> None:
    ok_resp = await api_client.post(
        "/api/v1/agents/response/demo-run",
        json={"prompt": "Verify human approval gate"},
    )
    assert ok_resp.status_code == 200
    ok_body = ok_resp.json()
    assert ok_body["is_demonstration"] is True
    assert ok_body["requires_human_approval"] is True

    bad_resp = await api_client.post(
        "/api/v1/agents/patrol/demo-run",
        json={"prompt": ""},
    )
    assert bad_resp.status_code == 422
    assert bad_resp.json()["error"]["code"] == "VALIDATION_ERROR"
