"""End-to-end automated tests covering Phases 3 through 8."""

import uuid

import httpx
import pytest


async def _register(client: httpx.AsyncClient, role: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"e2e-{role}-{uuid.uuid4().hex[:6]}@aegis.local",
            "full_name": f"E2E {role}",
            "password": "StrongPassword!123",
            "role": role,
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_full_end_to_end_phases_3_to_8(api_client: httpx.AsyncClient) -> None:
    analyst = await _register(api_client, "analyst")
    lead = await _register(api_client, "lead_investigator")

    # 1. Import synthetic complaints sharing a UPI indicator
    ref1 = f"NCRP-E2E-{uuid.uuid4().hex[:5].upper()}"
    ref2 = f"NCRP-E2E-{uuid.uuid4().hex[:5].upper()}"
    shared_upi = f"e2e{uuid.uuid4().hex[:4]}@ybl"
    csv_data = (
        "reference_number,category,summary\n"
        f"{ref1},UPI Fraud,Transferred to {shared_upi} via https://e2e-demo.example.com\n"
        f"{ref2},UPI Fraud,Second report citing {shared_upi} UTR1234567890\n"
    ).encode("utf-8")

    prev = await api_client.post(
        "/api/v1/complaints/import/preview",
        files={"file": ("e2e.csv", csv_data, "text/csv")},
        headers=analyst,
    )
    assert prev.status_code == 200
    conf = await api_client.post(
        "/api/v1/complaints/import/confirm",
        json={"import_id": prev.json()["import_id"], "column_mapping": prev.json()["suggested_mapping"]},
        headers=analyst,
    )
    assert conf.status_code == 200
    assert conf.json()["imported_rows"] == 2

    comp_id = (await api_client.get(f"/api/v1/complaints?search={ref1}")).json()["items"][0]["id"]

    # 2. Phase 4: Neural Threat Graph & Intelligence Memory
    graph = await api_client.get("/api/v1/threat-graph")
    assert graph.status_code == 200
    g_body = graph.json()
    assert g_body["analytics"]["connected_complaint_groups"] >= 1
    assert any(e["data"]["relationship"] == "SHARES_INDICATOR" for e in g_body["edges"])

    mem = await api_client.post(
        "/api/v1/intelligence-memory",
        json={
            "entry_type": "investigator_annotation",
            "title": "Verified E2E Pattern",
            "content": "Synthetic verified memory record.",
            "source_reference": ref1,
            "is_verified": True,
        },
        headers=analyst,
    )
    assert mem.status_code == 201
    verified_mem = await api_client.get("/api/v1/intelligence-memory?verified_only=true")
    assert verified_mem.status_code == 200
    assert any(m["title"] == "Verified E2E Pattern" for m in verified_mem.json())

    # 3. Create Investigation & run Phase 3 6-agent workflow
    inv = await api_client.post(
        "/api/v1/investigations",
        json={"title": "E2E Full Lifecycle Case", "complaint_id": comp_id},
        headers=analyst,
    )
    assert inv.status_code == 201
    inv_id = inv.json()["id"]

    wf = await api_client.post(
        "/api/v1/agents/workflows/run",
        json={"prompt": "Synthesize case intelligence", "investigation_id": inv_id, "use_ollama": False},
        headers=analyst,
    )
    assert wf.status_code == 200
    wf_body = wf.json()
    assert wf_body["status"] == "awaiting_approval"
    assert len(wf_body["handoffs"]) == 5
    assert len(wf_body["reviews"]) == 6
    assert wf_body["memory"]["scope"] == "investigation_isolated"

    # SSE stream snapshot
    sse = await api_client.get(f"/api/v1/agents/stream/{wf_body['id']}")
    assert sse.status_code == 200
    assert "text/event-stream" in sse.headers["content-type"]

    # Human review checkpoint
    first_rev_id = wf_body["reviews"][0]["id"]
    rev = await api_client.post(
        f"/api/v1/agents/reviews/{first_rev_id}/decision",
        json={"review_decision": "approved", "verification_status": "verified", "review_notes": "Confirmed."},
        headers=lead,
    )
    assert rev.status_code == 200
    assert rev.json()["verification_status"] == "verified"

    # 4. Phase 5: Website inspection -> Evidence -> Custody transfer -> Safe viewer -> Timeline -> PDF/JSON Report
    wi = await api_client.post(
        "/api/v1/website-intelligence/inspect",
        json={"url": "http://127.0.0.1/blocked", "investigation_id": inv_id},
        headers=analyst,
    )
    assert wi.status_code == 200
    assert wi.json()["status"] == "blocked_unsafe"

    ev = await api_client.post(
        f"/api/v1/evidence/from-inspection/{wi.json()['id']}",
        headers=analyst,
    )
    assert ev.status_code == 201
    ev_id = ev.json()["id"]

    transfer = await api_client.post(
        f"/api/v1/evidence/{ev_id}/transfer",
        json={"recipient": "evidence-custodian", "reason": "Court archive prep"},
        headers=analyst,
    )
    assert transfer.status_code == 200
    assert len(transfer.json()["custody_log"]) == 2

    viewer = await api_client.get(f"/api/v1/evidence/{ev_id}/content")
    assert viewer.status_code == 200
    assert viewer.headers.get("x-content-type-options") == "nosniff"

    timeline = await api_client.get(f"/api/v1/investigations/{inv_id}/timeline")
    assert timeline.status_code == 200
    assert len(timeline.json()) >= 4

    rep = await api_client.post(
        "/api/v1/reports/generate",
        json={"investigation_id": inv_id},
        headers=analyst,
    )
    assert rep.status_code == 201
    rep_id = rep.json()["id"]
    assert rep.json()["status"] == "draft"

    pdf = await api_client.get(f"/api/v1/reports/{rep_id}/download?format=pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    # Analyst cannot approve report (403); Lead Investigator can (200)
    assert (await api_client.post(f"/api/v1/reports/{rep_id}/approve", headers=analyst)).status_code == 403
    assert (await api_client.post(f"/api/v1/reports/{rep_id}/approve", headers=lead)).json()["status"] == "approved"

    # 5. Phase 6: Monitoring, Alerts & Predictive Trends
    prof = await api_client.post(
        "/api/v1/monitoring/profiles",
        json={"name": "Public Advisory Feed", "approved_source": "https://example.org/advisories"},
        headers=analyst,
    )
    assert prof.status_code == 201
    paused = await api_client.post(
        f"/api/v1/monitoring/profiles/{prof.json()['id']}/status",
        json={"status": "paused"},
        headers=analyst,
    )
    assert paused.json()["status"] == "paused"

    alert = await api_client.post(
        "/api/v1/alerts",
        json={
            "title": "Shared UPI Cluster",
            "description": "Two complaints share an indicator.",
            "severity": "medium",
            "source_reference": shared_upi,
            "dedup_key": f"dedup-{shared_upi}",
        },
        headers=analyst,
    )
    assert alert.status_code == 201
    # Duplicate dedup_key returns existing alert instead of creating a duplicate
    dup_alert = await api_client.post(
        "/api/v1/alerts",
        json={
            "title": "Shared UPI Cluster",
            "description": "Duplicate attempt",
            "severity": "medium",
            "source_reference": shared_upi,
            "dedup_key": f"dedup-{shared_upi}",
        },
        headers=analyst,
    )
    assert dup_alert.json()["id"] == alert.json()["id"]

    resolved = await api_client.post(
        f"/api/v1/alerts/{alert.json()['id']}/transition",
        json={"action": "resolve", "resolution_notes": "Reviewed"},
        headers=analyst,
    )
    assert resolved.json()["status"] == "resolved"

    trends = await api_client.get("/api/v1/predictive/trends")
    assert trends.status_code == 200
    assert trends.json()["source"] == "real"

    # 6. Phase 7 & 8: Unified Dashboard, Audit & Tasks
    dash = await api_client.get("/api/v1/dashboard/unified")
    assert dash.status_code == 200
    assert dash.json()["metrics"]["total_complaints"] >= 2
    assert dash.json()["metrics"]["agent_workflow_runs"] >= 1

    audits = await api_client.get("/api/v1/audit/events")
    assert audits.status_code == 200
    assert audits.json()["total"] >= 5

    tasks = await api_client.get("/api/v1/tasks")
    assert tasks.status_code == 200
