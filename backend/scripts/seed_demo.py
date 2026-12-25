r"""Idempotent synthetic demonstration dataset seeder for AEGIS-X (Phase 9).

Run from backend/:
    .\.venv\Scripts\python.exe scripts/seed_demo.py

All seeded data uses fictional names, reserved .example domains, and explicit
[SIMULATED] markers so it is never confused with real investigation records.
"""

import asyncio
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys

# Ensure backend root is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select

from app.core.security import hash_password
from app.database.base import Base
from app.database.session import get_engine, get_session_factory
from app.evidence.evidence_service import compute_sha256_json
from app.intelligence.processor import process_complaint_indicators
from app.intelligence.risk_assessor import assess_risk_deterministically
from app.intelligence.website_inspector import evaluate_observable_rules
from app.models.audit import AuditEvent
from app.models.identity import Role, User
from app.models.investigation import Complaint, Investigation, Report
from app.models.phase2 import (
    EvidenceRecord,
    ExplainableRiskAssessment,
    WebsiteInspection,
)
from app.models.phases3_8 import (
    AgentFindingReview,
    IntelligenceMemoryEntry,
    MonitoringProfile,
    SecurityAlert,
)
from app.services.report_service import build_structured_report_payload
from app.workflows.phase3_orchestrator import execute_phase3_workflow


async def _ensure_role(db, name: str, description: str) -> Role:
    role = (await db.execute(select(Role).where(Role.name == name))).scalars().first()
    if role is None:
        role = Role(name=name, description=description, permissions={"demo": True})
        db.add(role)
        await db.flush()
    return role


async def _ensure_user(db, email: str, full_name: str, password: str, role: Role) -> User:
    user = (await db.execute(select(User).where(User.email == email))).scalars().first()
    if user is None:
        user = User(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            role_id=role.id,
            is_active=True,
        )
        db.add(user)
        await db.flush()
    return user


async def seed_demo_data() -> dict[str, int]:
    """Seed one complete, idempotent [SIMULATED] investigation scenario."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    demo_password = os.environ.get("AEGIS_DEMO_PASSWORD", "").strip()
    if len(demo_password) < 12:
        raise RuntimeError(
            "AEGIS_DEMO_PASSWORD must be explicitly set to a strong password "
            "(at least 12 characters) before running seed_demo.py."
        )
    stats = {"complaints_created": 0, "investigations_created": 0, "reports_created": 0}
    now = datetime.now(timezone.utc)

    factory = get_session_factory()
    async with factory() as db:
        lead_role = await _ensure_role(db, "lead_investigator", "Lead Investigator")
        analyst_role = await _ensure_role(db, "analyst", "Cyber Analyst")
        lead_user = await _ensure_user(
            db, "lead@aegis-demo.example", "[SIMULATED] Lead Investigator", demo_password, lead_role
        )
        await _ensure_user(
            db, "analyst@aegis-demo.example", "[SIMULATED] Demo Analyst", demo_password, analyst_role
        )

        synthetic_complaints = [
            {
                "reference_number": "SIM-NCRP-2026-001",
                "category": "UPI Fraud",
                "summary": (
                    "[SIMULATED] Complainant directed to http://kyc-update.example.com/verify "
                    "and instructed to transfer INR 4,500 to demo-merchant@ybl with reference "
                    "UTR202600001111. Contacted via +91 9000000101 and support@fake-help.example.org."
                ),
                "loss": 4500.0,
                "days_ago": 3,
            },
            {
                "reference_number": "SIM-NCRP-2026-002",
                "category": "UPI Fraud",
                "summary": (
                    "[SIMULATED] Second fictional report referencing demo-merchant@ybl and "
                    "https://t.me/simulated_alerts_channel. Payment ref TXN202600002222."
                ),
                "loss": 8200.0,
                "days_ago": 2,
            },
            {
                "reference_number": "SIM-NCRP-2026-003",
                "category": "Phishing",
                "summary": (
                    "[SIMULATED] Third fictional report citing http://kyc-update.example.com/verify "
                    "and WhatsApp link https://wa.me/919000000101."
                ),
                "loss": 1200.0,
                "days_ago": 1,
            },
        ]

        created_complaints: list[Complaint] = []
        for item in synthetic_complaints:
            existing = (
                await db.execute(
                    select(Complaint).where(
                        Complaint.reference_number == item["reference_number"]
                    )
                )
            ).scalars().first()
            if existing is None:
                comp = Complaint(
                    reference_number=item["reference_number"],
                    source="SIMULATED_DEMO",
                    category=item["category"],
                    summary=item["summary"],
                    status="intake",
                    reported_loss_amount=item["loss"],
                    currency="INR",
                    incident_timestamp=now - timedelta(days=item["days_ago"]),
                    raw_record_json={"simulated": True, **item},
                    created_at=now - timedelta(days=item["days_ago"]),
                )
                db.add(comp)
                await db.flush()
                await process_complaint_indicators(
                    db, comp, {"summary": item["summary"]}
                )
                stats["complaints_created"] += 1
                created_complaints.append(comp)
            else:
                created_complaints.append(existing)

        lead_comp = created_complaints[0]

        # Investigation
        inv = (
            await db.execute(
                select(Investigation).where(Investigation.case_number == "CASE-SIM-2026-001")
            )
        ).scalars().first()
        if inv is None:
            inv = Investigation(
                case_number="CASE-SIM-2026-001",
                title="[SIMULATED] Shared KYC & UPI Investigation",
                description=(
                    "Demonstration case correlating three fictional [SIMULATED] complaints "
                    "sharing reserved .example URLs and synthetic UPI identifiers."
                ),
                status="open",
                priority="high",
                complaint_id=lead_comp.id,
                lead_investigator_id=lead_user.id,
                notes_json=[
                    {
                        "id": "sim-note-1",
                        "author": "lead@aegis-demo.example",
                        "content": "[SIMULATED] Initial triage note: shared string observed; awaiting human verification.",
                        "created_at": now.isoformat(),
                    }
                ],
                activity_log_json=[
                    {
                        "timestamp": now.isoformat(),
                        "actor": "seed_demo",
                        "action": "investigation.created",
                        "detail": "Seeded synthetic demonstration case CASE-SIM-2026-001.",
                    }
                ],
            )
            db.add(inv)
            await db.flush()
            stats["investigations_created"] += 1

        # Website Inspection snapshot (static/disabled — never contacts external hosts)
        wi = (
            await db.execute(
                select(WebsiteInspection).where(
                    WebsiteInspection.submitted_url == "http://kyc-update.example.com/verify"
                )
            )
        ).scalars().first()
        if wi is None:
            chars, pats = evaluate_observable_rules(
                "http://kyc-update.example.com/verify",
                "http",
                "kyc-update.example.com",
                [],
                {},
            )
            wi = WebsiteInspection(
                investigation_id=inv.id,
                submitted_url="http://kyc-update.example.com/verify",
                normalized_url="http://kyc-update.example.com/verify",
                hostname="kyc-update.example.com",
                scheme="http",
                status="disabled",
                observable_characteristics_json=chars,
                suspicious_patterns_json=pats,
                verification_status="unverified_observation",
                error_detail="[SIMULATED] Static validation snapshot; no outbound HTTP request sent.",
                requested_by="seed_demo",
            )
            db.add(wi)
            await db.flush()

        # Evidence snapshot
        ev = (
            await db.execute(
                select(EvidenceRecord).where(
                    EvidenceRecord.source_reference == "SIM-EVIDENCE-2026-001"
                )
            )
        ).scalars().first()
        if ev is None:
            snapshot = {
                "simulated": True,
                "url": wi.normalized_url,
                "patterns": wi.suspicious_patterns_json,
                "note": "Synthetic static inspection snapshot for hackathon demonstration.",
            }
            digest = compute_sha256_json(snapshot)
            ev = EvidenceRecord(
                title="[SIMULATED] Static Metadata: kyc-update.example.com",
                evidence_type="website_inspection",
                source_reference="SIM-EVIDENCE-2026-001",
                collection_method="simulated_static_snapshot",
                sha256_hash=digest,
                metadata_json=snapshot,
                custody_log_json=[
                    {
                        "timestamp": now.isoformat(),
                        "actor": "seed_demo",
                        "action": "evidence.snapshot_created",
                        "sha256_hash": digest,
                    }
                ],
                is_immutable=True,
                verification_status="collected_unverified",
                investigation_id=inv.id,
                complaint_id=lead_comp.id,
                website_inspection_id=wi.id,
                collected_by="seed_demo",
            )
            db.add(ev)
            await db.flush()

        # Risk Assessment
        ra = (
            await db.execute(
                select(ExplainableRiskAssessment).where(
                    ExplainableRiskAssessment.investigation_id == inv.id
                )
            )
        ).scalars().first()
        if ra is None:
            result = assess_risk_deterministically(
                risk_category="upi_fraud_and_phishing",
                indicator_count=6,
                shared_indicator_count=2,
                website_patterns=wi.suspicious_patterns_json,
                evidence_count=1,
            )
            db.add(
                ExplainableRiskAssessment(
                    investigation_id=inv.id,
                    complaint_id=lead_comp.id,
                    risk_category=result.risk_category,
                    risk_level=result.risk_level,
                    supporting_indicators_json=[{"value": "demo-merchant@ybl", "shared_complaints": 2}],
                    evidence_references_json=[{"title": ev.title, "sha256_prefix": ev.sha256_hash[:12]}],
                    triggered_rules_json=result.triggered_rules,
                    explanation=f"[SIMULATED] {result.explanation}",
                    confidence_limitations=result.confidence_limitations,
                    verification_status="unverified_assessment",
                    assessed_by="seed_demo",
                )
            )

        # Intelligence Memory
        mem = (
            await db.execute(
                select(IntelligenceMemoryEntry).where(
                    IntelligenceMemoryEntry.source_reference == "SIM-MEM-2026-001"
                )
            )
        ).scalars().first()
        if mem is None:
            db.add(
                IntelligenceMemoryEntry(
                    entry_type="investigation_summary",
                    title="[SIMULATED] Pattern Note: Shared Demo UPI",
                    content="Synthetic indicator demo-merchant@ybl appears across 2 fictional complaints. Requires independent human verification.",
                    source_reference="SIM-MEM-2026-001",
                    is_verified=True,
                    investigation_id=inv.id,
                    created_by="lead@aegis-demo.example",
                )
            )

        # Monitoring Profile & Alert
        prof = (
            await db.execute(
                select(MonitoringProfile).where(
                    MonitoringProfile.name == "[SIMULATED] Demo Public Advisory Feed"
                )
            )
        ).scalars().first()
        if prof is None:
            db.add(
                MonitoringProfile(
                    name="[SIMULATED] Demo Public Advisory Feed",
                    approved_source="https://advisories.example.org/feed.json",
                    source_type="official_advisory",
                    schedule_label="manual",
                    status="active",
                    reliability_rating="medium",
                    notes="Synthetic monitoring profile for demonstration only.",
                    created_by="lead@aegis-demo.example",
                )
            )

        alert = (
            await db.execute(
                select(SecurityAlert).where(
                    SecurityAlert.dedup_key == "sim-alert-demo-merchant-ybl"
                )
            )
        ).scalars().first()
        if alert is None:
            db.add(
                SecurityAlert(
                    title="[SIMULATED] Shared Synthetic UPI Identifier",
                    description="demo-merchant@ybl observed in 2 fictional [SIMULATED] complaints.",
                    severity="medium",
                    status="open",
                    source_reference="SIM-NCRP-2026-001",
                    dedup_key="sim-alert-demo-merchant-ybl",
                )
            )

        # 6-Agent Workflow (run once per demo case)
        await db.commit()
        existing_review = (
            await db.execute(
                select(AgentFindingReview).where(
                    AgentFindingReview.investigation_id == inv.id
                )
            )
        ).scalars().first()
        if existing_review is None:
            run = await execute_phase3_workflow(
                db=db,
                prompt="[SIMULATED] Analyze synthetic KYC/UPI demonstration case.",
                started_by="seed_demo",
                investigation_id=inv.id,
                use_ollama=False,
            )
            first_rev = (
                await db.execute(
                    select(AgentFindingReview).where(
                        AgentFindingReview.workflow_run_id == run.id,
                        AgentFindingReview.agent_role == "patrol",
                    )
                )
            ).scalars().first()
            if first_rev:
                first_rev.review_decision = "approved"
                first_rev.verification_status = "verified"
                first_rev.reviewer = "lead@aegis-demo.example"
                first_rev.review_notes = "[SIMULATED] Approved during demo seed."
                first_rev.reviewed_at = now

        # Draft Report
        rep = (
            await db.execute(
                select(Report).where(
                    Report.title == "[SIMULATED] Demonstration Report — CASE-SIM-2026-001"
                )
            )
        ).scalars().first()
        if rep is None:
            payload = await build_structured_report_payload(db, inv)
            db.add(
                Report(
                    title="[SIMULATED] Demonstration Report — CASE-SIM-2026-001",
                    report_type="investigation_draft",
                    status="draft",
                    content_markdown=json.dumps(payload, indent=2),
                    generated_by="lead@aegis-demo.example",
                    investigation_id=inv.id,
                )
            )
            stats["reports_created"] += 1

        db.add(
            AuditEvent(
                action="demo_seed.executed",
                resource_type="system",
                resource_id="CASE-SIM-2026-001",
                outcome="success",
                details="[SIMULATED] Idempotent demo seed completed.",
            )
        )
        await db.commit()
    return stats


if __name__ == "__main__":
    result = asyncio.run(seed_demo_data())
    print(f"AEGIS-X Demo Seed Complete: {result}")
