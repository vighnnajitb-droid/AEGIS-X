"""Comprehensive Phase 2 tests: Website inspector (SSRF/redirects/timeouts), Payment intelligence, Evidence integrity, Risk assessment, and RBAC."""

import uuid

import httpx
import pytest

from app.intelligence.payment_intelligence import normalize_payment_identifier
from app.intelligence.risk_assessor import assess_risk_deterministically
from app.intelligence.website_inspector import (
    InvalidUrlError,
    UnsafeDestinationError,
    inspect_website_safely,
    normalize_and_validate_url,
    reset_rate_limits,
    validate_public_destination,
)


async def _register_header(client: httpx.AsyncClient, role: str = "analyst") -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"p2-{role}-{uuid.uuid4().hex[:6]}@aegis.local",
            "full_name": f"Phase2 {role}",
            "password": "StrongPassword!123",
            "role": role,
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_url_validation_and_normalization() -> None:
    norm, scheme, host = normalize_and_validate_url("HTTP://Example.COM")
    assert norm == "http://example.com/"
    assert scheme == "http"
    assert host == "example.com"

    with pytest.raises(InvalidUrlError):
        normalize_and_validate_url("file:///etc/passwd")

    with pytest.raises(InvalidUrlError):
        normalize_and_validate_url("https://user:pass@example.com/login")

    with pytest.raises(UnsafeDestinationError):
        normalize_and_validate_url("https://example.com:8443/admin")


@pytest.mark.parametrize(
    "unsafe_host",
    ["localhost", "127.0.0.1", "10.0.0.5", "192.168.1.10", "169.254.169.254", "internal.local"],
)
def test_unsafe_destinations_rejected(unsafe_host: str) -> None:
    with pytest.raises(UnsafeDestinationError):
        validate_public_destination(unsafe_host, resolve_dns=False)


@pytest.mark.asyncio
async def test_redirect_ssrf_bypass_and_timeout_handling() -> None:
    reset_rate_limits()

    def _redirect_to_loopback(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "http://127.0.0.1/secret"})

    blocked = await inspect_website_safely(
        "https://93.184.216.34/start",
        enabled_override=True,
        transport=httpx.MockTransport(_redirect_to_loopback),
        resolve_dns=False,
    )
    assert blocked.status == "blocked_unsafe"
    assert "Redirect target blocked" in (blocked.error_detail or "")

    def _raise_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    timed_out = await inspect_website_safely(
        "https://93.184.216.34/slow",
        enabled_override=True,
        transport=httpx.MockTransport(_raise_timeout),
        resolve_dns=False,
    )
    assert timed_out.status == "timeout"

    def _safe_html(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"Content-Type": "text/html", "Server": "synthetic-server"},
            text="<html><head><title>Synthetic Portal</title></head><body>ok</body></html>",
        )

    ok = await inspect_website_safely(
        "http://93.184.216.34/login",
        enabled_override=True,
        transport=httpx.MockTransport(_safe_html),
        resolve_dns=False,
    )
    assert ok.status == "completed"
    assert ok.page_title == "Synthetic Portal"
    assert any(p["rule_id"] == "HTTP_WITHOUT_TLS" for p in ok.suspicious_patterns)
    assert any(p["rule_id"] == "IP_LITERAL_HOST" for p in ok.suspicious_patterns)


def test_payment_normalization_and_risk_explanation() -> None:
    assert normalize_payment_identifier("upi_id", " Merchant@YBL ") == "merchant@ybl"
    assert normalize_payment_identifier("payment_reference", "UTR:1234-5678") == "12345678"

    risk = assess_risk_deterministically(
        risk_category="upi_fraud",
        indicator_count=6,
        shared_indicator_count=2,
        website_patterns=[{"rule_id": "HTTP_WITHOUT_TLS", "severity": "medium"}],
        evidence_count=0,
    )
    assert risk.risk_level == "high"
    assert "not proof of fraud or criminality" in risk.explanation
    assert any(r["rule"] == "NO_PRESERVED_EVIDENCE_ATTACHED" for r in risk.triggered_rules)


@pytest.mark.asyncio
async def test_phase2_endpoints_rbac_evidence_integrity_and_dashboard(
    api_client: httpx.AsyncClient,
) -> None:
    # Unauthenticated mutation rejected
    unauth = await api_client.post(
        "/api/v1/website-intelligence/inspect",
        json={"url": "https://example.com"},
    )
    assert unauth.status_code == 401

    viewer_headers = await _register_header(api_client, role="viewer")
    forbidden = await api_client.post(
        "/api/v1/website-intelligence/inspect",
        json={"url": "https://example.com"},
        headers=viewer_headers,
    )
    assert forbidden.status_code == 403

    analyst_headers = await _register_header(api_client, role="analyst")

    # SSRF attempt via API is recorded as blocked_unsafe
    blocked_resp = await api_client.post(
        "/api/v1/website-intelligence/inspect",
        json={"url": "http://127.0.0.1/admin"},
        headers=analyst_headers,
    )
    assert blocked_resp.status_code == 200
    assert blocked_resp.json()["status"] == "blocked_unsafe"
    insp_id = blocked_resp.json()["id"]

    # Preserve inspection snapshot as immutable evidence and verify SHA-256
    snap = await api_client.post(
        f"/api/v1/evidence/from-inspection/{insp_id}",
        headers=analyst_headers,
    )
    assert snap.status_code == 201
    ev_id = snap.json()["id"]
    assert "stored_filename" not in snap.json()

    ver = await api_client.get(f"/api/v1/evidence/{ev_id}/verify")
    assert ver.status_code == 200
    assert ver.json()["integrity_verified"] is True

    # Upload file evidence and verify SHA-256
    file_ev = await api_client.post(
        "/api/v1/evidence",
        data={
            "title": "Synthetic Header Log",
            "source_reference": "NCRP-P2-1",
            "evidence_type": "document",
            "collection_method": "manual_upload",
        },
        files={"file": ("headers.txt", b"HTTP/1.1 200 OK\r\n", "text/plain")},
        headers=analyst_headers,
    )
    assert file_ev.status_code == 201
    file_ver = await api_client.get(f"/api/v1/evidence/{file_ev.json()['id']}/verify")
    assert file_ver.status_code == 200
    assert file_ver.json()["integrity_verified"] is True

    # Create explainable risk assessment
    ra = await api_client.post(
        "/api/v1/risk-assessments",
        json={"risk_category": "phishing", "website_inspection_id": insp_id},
        headers=analyst_headers,
    )
    assert ra.status_code == 201
    assert ra.json()["verification_status"] == "unverified_assessment"

    # Phase 2 dashboard stats come from real DB
    dash = await api_client.get("/api/v1/dashboard/phase2")
    assert dash.status_code == 200
    body = dash.json()
    assert body["source"] == "real"
    assert body["total_website_inspections"] >= 1
    assert body["blocked_unsafe_inspections"] >= 1
    assert body["total_evidence_records"] >= 2
    assert body["total_risk_assessments"] >= 1
