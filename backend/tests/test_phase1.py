"""Comprehensive Phase 1 backend tests: CSV/XLSX import, extraction, correlation, RBAC, and investigations."""

import io
import uuid

import httpx
from openpyxl import Workbook
import pytest

from app.intelligence.extractor import extract_indicators_from_text
from app.intelligence.file_parser import sanitize_spreadsheet_cell


def _build_xlsx_bytes(headers: list[str], rows: list[list[str]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


async def _register_and_header(
    client: httpx.AsyncClient, role: str = "analyst"
) -> dict[str, str]:
    email = f"{role}-{uuid.uuid4().hex[:6]}@aegis.local"
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": f"Test {role}",
            "password": "StrongPassword!123",
            "role": role,
        },
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_formula_injection_sanitization() -> None:
    assert sanitize_spreadsheet_cell("=CMD|' /C calc'!A0").startswith("'=CMD")
    assert sanitize_spreadsheet_cell("+SUM(A1:A2)").startswith("'+SUM")
    assert sanitize_spreadsheet_cell("normal_text") == "normal_text"


def test_deterministic_indicator_extraction_all_types() -> None:
    sample = (
        "Victim directed to https://fake-bank-kyc.example.com/login hosted at 198.51.100.42 "
        "and bare domain scam-portal.xyz. Sent INR 5000 to scammer@ybl with UTR123456789012. "
        "Contacted via helpdesk@example.org, phone +91 9876543210, "
        "Telegram https://t.me/fake_alerts_chan, WhatsApp https://wa.me/919876543210, "
        "and Instagram https://instagram.com/fake_promo_page."
    )
    extracted = extract_indicators_from_text(sample, source_field="summary")
    types = {e.indicator_type for e in extracted}
    assert {
        "url",
        "domain",
        "ip_address",
        "upi_id",
        "payment_reference",
        "email",
        "phone_number",
        "telegram",
        "whatsapp",
        "social_media",
    }.issubset(types)
    assert all(e.verification_status == "unverified_lead" for e in extracted)


@pytest.mark.asyncio
async def test_authorization_and_rbac_on_mutations(api_client: httpx.AsyncClient) -> None:
    csv_bytes = b"reference_number,category,summary\nNCRP-AUTH-1,Phishing,Test\n"
    # Unauthenticated -> 401
    unauth = await api_client.post(
        "/api/v1/complaints/import/preview",
        files={"file": ("test.csv", csv_bytes, "text/csv")},
    )
    assert unauth.status_code == 401

    # Viewer role -> 403
    viewer_headers = await _register_and_header(api_client, role="viewer")
    forbidden = await api_client.post(
        "/api/v1/complaints/import/preview",
        files={"file": ("test.csv", csv_bytes, "text/csv")},
        headers=viewer_headers,
    )
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_invalid_file_and_missing_columns_rejected(
    api_client: httpx.AsyncClient,
) -> None:
    headers = await _register_and_header(api_client, role="analyst")

    bad_ext = await api_client.post(
        "/api/v1/complaints/import/preview",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        headers=headers,
    )
    assert bad_ext.status_code == 400

    missing_csv = b"col_a,col_b\nfoo,bar\n"
    preview = await api_client.post(
        "/api/v1/complaints/import/preview",
        files={"file": ("missing.csv", missing_csv, "text/csv")},
        headers=headers,
    )
    assert preview.status_code == 200
    body = preview.json()
    assert len(body["missing_required_fields"]) == 3

    confirm = await api_client.post(
        "/api/v1/complaints/import/confirm",
        json={"import_id": body["import_id"], "column_mapping": {}},
        headers=headers,
    )
    assert confirm.status_code == 400


@pytest.mark.asyncio
async def test_csv_import_shared_indicators_and_investigation_room(
    api_client: httpx.AsyncClient,
) -> None:
    headers = await _register_and_header(api_client, role="analyst")
    ref1 = f"NCRP-SYN-{uuid.uuid4().hex[:6].upper()}"
    ref2 = f"NCRP-SYN-{uuid.uuid4().hex[:6].upper()}"
    shared_upi = f"shared{uuid.uuid4().hex[:4]}@ybl"

    csv_content = (
        "ack_no,crime_type,complaint_details,phone,email\n"
        f"{ref1},UPI Fraud,Paid to {shared_upi} via https://synthetic-pay.example.com,+919876543210,bad-email\n"
        f"{ref2},UPI Fraud,Another victim transferred to {shared_upi} UTR9988776655,+919123456789,victim2@example.org\n"
        f"{ref1},UPI Fraud,Duplicate row should be flagged,+919876543210,dup@example.org\n"
    ).encode("utf-8")

    # Preview
    prev = await api_client.post(
        "/api/v1/complaints/import/preview",
        files={"file": ("synthetic_ncrp.csv", csv_content, "text/csv")},
        headers=headers,
    )
    assert prev.status_code == 200
    prev_body = prev.json()
    assert prev_body["total_rows"] == 3
    assert prev_body["duplicate_rows"] == 1
    assert prev_body["warning_count"] >= 2  # duplicate + invalid email

    # Confirm
    conf = await api_client.post(
        "/api/v1/complaints/import/confirm",
        json={
            "import_id": prev_body["import_id"],
            "column_mapping": prev_body["suggested_mapping"],
            "skip_duplicates": True,
        },
        headers=headers,
    )
    assert conf.status_code == 200
    conf_body = conf.json()
    assert conf_body["imported_rows"] == 2
    assert conf_body["duplicate_rows"] == 1
    assert conf_body["indicators_extracted"] >= 4

    # Search & pagination
    listed = await api_client.get(f"/api/v1/complaints?search={ref1}&page=1&page_size=10")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    comp_id = listed.json()["items"][0]["id"]

    # Complaint details & audit history
    detail = await api_client.get(f"/api/v1/complaints/{comp_id}")
    assert detail.status_code == 200
    assert detail.json()["source_filename"] == "synthetic_ncrp.csv"
    assert len(detail.json()["processing_history"]) >= 1
    assert "stored_filename" not in detail.json()  # never leak internal file storage names

    # Shared indicator discovery
    ind_list = await api_client.get(
        f"/api/v1/indicators?indicator_type=upi_id&search={shared_upi}&shared_only=true"
    )
    assert ind_list.status_code == 200
    assert ind_list.json()["total"] == 1
    upi_ind = ind_list.json()["items"][0]
    assert upi_ind["related_complaint_count"] == 2

    rel = await api_client.get(f"/api/v1/indicators/{upi_ind['id']}/related-complaints")
    assert rel.status_code == 200
    assert len(rel.json()["related_complaints"]) == 2
    assert "does not automatically imply common ownership" in rel.json()["disclaimer"]

    # Create investigation, add note, run 6-agent analysis
    inv = await api_client.post(
        "/api/v1/investigations",
        json={"title": "Synthetic UPI Correlation Case", "complaint_id": comp_id},
        headers=headers,
    )
    assert inv.status_code == 201
    inv_id = inv.json()["id"]

    noted = await api_client.post(
        f"/api/v1/investigations/{inv_id}/notes",
        json={"content": "Verified synthetic complaint reference."},
        headers=headers,
    )
    assert noted.status_code == 200
    assert len(noted.json()["notes"]) == 1
    assert len(noted.json()["related_complaints"]) == 1

    analysis = await api_client.post(
        f"/api/v1/investigations/{inv_id}/analyze",
        headers=headers,
    )
    assert analysis.status_code == 200
    analysis_body = analysis.json()
    assert len(analysis_body["ai_observations"]) == 6
    assert analysis_body["requires_human_review"] is True
    assert analysis_body["human_verified_conclusions"] == []

    # Real dashboard stats
    stats = await api_client.get("/api/v1/dashboard/complaint-intelligence")
    assert stats.status_code == 200
    assert stats.json()["total_complaints"] >= 2
    assert stats.json()["shared_indicators_count"] >= 1


@pytest.mark.asyncio
async def test_xlsx_import_workflow(api_client: httpx.AsyncClient) -> None:
    headers = await _register_and_header(api_client, role="analyst")
    ref = f"NCRP-XLSX-{uuid.uuid4().hex[:6].upper()}"
    xlsx_bytes = _build_xlsx_bytes(
        ["reference_number", "category", "summary"],
        [[ref, "Phishing", "Synthetic phishing link https://xlsx-test.example.net"]],
    )

    prev = await api_client.post(
        "/api/v1/complaints/import/preview",
        files={
            "file": (
                "synthetic.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        headers=headers,
    )
    assert prev.status_code == 200
    prev_body = prev.json()
    assert prev_body["total_rows"] == 1

    conf = await api_client.post(
        "/api/v1/complaints/import/confirm",
        json={
            "import_id": prev_body["import_id"],
            "column_mapping": prev_body["suggested_mapping"],
        },
        headers=headers,
    )
    assert conf.status_code == 200
    assert conf.json()["imported_rows"] == 1
