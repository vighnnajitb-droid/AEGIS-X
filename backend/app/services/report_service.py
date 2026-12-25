"""Phase 5 investigation timeline builder and PDF/JSON report generator."""

from datetime import datetime, timezone
import io
from typing import Any
import uuid

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.investigation import (
    Complaint,
    ComplaintIndicator,
    Indicator,
    Investigation,
)
from app.models.phase2 import (
    EvidenceRecord,
    ExplainableRiskAssessment,
    WebsiteInspection,
)
from app.models.phases3_8 import AgentFindingReview, AgentWorkflowRun


async def build_investigation_timeline(
    db: AsyncSession,
    investigation_id: uuid.UUID,
) -> list[dict[str, Any]]:
    """Aggregate all timestamped events for an investigation in chronological order."""
    events: list[dict[str, Any]] = []
    inv = (
        await db.execute(
            select(Investigation).where(Investigation.id == investigation_id)
        )
    ).scalars().first()
    if inv is None:
        return events

    events.append(
        {
            "timestamp": inv.created_at.isoformat(),
            "event_type": "investigation_created",
            "source": inv.case_number,
            "summary": f"Investigation opened: {inv.title}",
        }
    )

    for act in inv.activity_log_json or []:
        events.append(
            {
                "timestamp": act.get("timestamp", inv.created_at.isoformat()),
                "event_type": act.get("action", "activity"),
                "source": act.get("actor", "system"),
                "summary": act.get("detail", ""),
            }
        )

    if inv.complaint_id:
        comp = (
            await db.execute(select(Complaint).where(Complaint.id == inv.complaint_id))
        ).scalars().first()
        if comp:
            events.append(
                {
                    "timestamp": comp.created_at.isoformat(),
                    "event_type": "complaint_imported",
                    "source": comp.reference_number,
                    "summary": f"Complaint imported ({comp.category}).",
                }
            )
            links = (
                await db.execute(
                    select(ComplaintIndicator).where(
                        ComplaintIndicator.complaint_id == comp.id
                    )
                )
            ).scalars().all()
            if links:
                events.append(
                    {
                        "timestamp": links[0].extracted_at.isoformat(),
                        "event_type": "indicators_extracted",
                        "source": comp.reference_number,
                        "summary": f"{len(links)} indicator link(s) extracted deterministically.",
                    }
                )

    for wi in (
        await db.execute(
            select(WebsiteInspection).where(
                WebsiteInspection.investigation_id == investigation_id
            )
        )
    ).scalars().all():
        events.append(
            {
                "timestamp": wi.inspected_at.isoformat(),
                "event_type": "website_inspection",
                "source": wi.hostname or wi.submitted_url,
                "summary": f"Website inspection finished with status '{wi.status}'.",
            }
        )

    for ev in (
        await db.execute(
            select(EvidenceRecord).where(
                EvidenceRecord.investigation_id == investigation_id
            )
        )
    ).scalars().all():
        events.append(
            {
                "timestamp": ev.collected_at.isoformat(),
                "event_type": "evidence_collected",
                "source": ev.collected_by,
                "summary": f"Evidence '{ev.title}' hashed ({ev.sha256_hash[:12]}...).",
            }
        )

    for ra in (
        await db.execute(
            select(ExplainableRiskAssessment).where(
                ExplainableRiskAssessment.investigation_id == investigation_id
            )
        )
    ).scalars().all():
        events.append(
            {
                "timestamp": ra.assessed_at.isoformat(),
                "event_type": "risk_assessment",
                "source": ra.assessed_by,
                "summary": f"Risk assessed as '{ra.risk_level}' ({ra.risk_category}).",
            }
        )

    for run in (
        await db.execute(
            select(AgentWorkflowRun).where(
                AgentWorkflowRun.investigation_id == investigation_id
            )
        )
    ).scalars().all():
        events.append(
            {
                "timestamp": run.started_at.isoformat(),
                "event_type": "agent_workflow",
                "source": run.started_by,
                "summary": f"6-agent workflow ({run.inference_backend}) status: {run.status}.",
            }
        )

    events.sort(key=lambda e: str(e.get("timestamp", "")))
    return events


async def build_structured_report_payload(
    db: AsyncSession,
    investigation: Investigation,
) -> dict[str, Any]:
    """Build a complete structured JSON report separating facts, AI observations, and human review."""
    complaint_data: dict[str, Any] | None = None
    indicators_data: list[dict[str, Any]] = []

    if investigation.complaint_id:
        comp = (
            await db.execute(
                select(Complaint).where(Complaint.id == investigation.complaint_id)
            )
        ).scalars().first()
        if comp:
            complaint_data = {
                "reference_number": comp.reference_number,
                "category": comp.category,
                "summary": comp.summary,
                "status": comp.status,
            }
            rows = (
                await db.execute(
                    select(Indicator)
                    .join(ComplaintIndicator, ComplaintIndicator.indicator_id == Indicator.id)
                    .where(ComplaintIndicator.complaint_id == comp.id)
                )
            ).scalars().all()
            seen = set()
            for ind in rows:
                if ind.id in seen:
                    continue
                seen.add(ind.id)
                indicators_data.append(
                    {
                        "type": ind.indicator_type,
                        "normalized_value": ind.normalized_value or ind.value,
                        "validation_status": ind.validation_status,
                        "verification_status": ind.verification_status,
                    }
                )

    evidence_rows = (
        await db.execute(
            select(EvidenceRecord).where(
                EvidenceRecord.investigation_id == investigation.id
            )
        )
    ).scalars().all()
    risk_rows = (
        await db.execute(
            select(ExplainableRiskAssessment).where(
                ExplainableRiskAssessment.investigation_id == investigation.id
            )
        )
    ).scalars().all()
    reviews = (
        await db.execute(
            select(AgentFindingReview).where(
                AgentFindingReview.investigation_id == investigation.id
            )
        )
    ).scalars().all()
    web_rows = (
        await db.execute(
            select(WebsiteInspection).where(
                WebsiteInspection.investigation_id == investigation.id
            )
        )
    ).scalars().all()

    return {
        "report_metadata": {
            "case_number": investigation.case_number,
            "title": investigation.title,
            "status": "draft",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "review_notice": "DRAFT — Requires authorized human investigator review before release.",
        },
        "observed_facts": {
            "complaint": complaint_data,
            "extracted_indicators": indicators_data,
            "website_observations": [
                {
                    "url": w.normalized_url or w.submitted_url,
                    "status": w.status,
                    "http_status_code": w.http_status_code,
                    "patterns": w.suspicious_patterns_json,
                }
                for w in web_rows
            ],
            "evidence_references": [
                {
                    "id": str(e.id),
                    "title": e.title,
                    "sha256_hash": e.sha256_hash,
                    "source_reference": e.source_reference,
                }
                for e in evidence_rows
            ],
        },
        "risk_assessments": [
            {
                "risk_category": r.risk_category,
                "risk_level": r.risk_level,
                "explanation": r.explanation,
                "limitations": r.confidence_limitations,
            }
            for r in risk_rows
        ],
        "ai_observations": [
            {
                "agent": rv.agent_name,
                "summary": rv.finding_summary,
                "verification_status": rv.verification_status,
                "review_decision": rv.review_decision,
            }
            for rv in reviews
        ],
        "human_verified_conclusions": [
            {
                "agent": rv.agent_name,
                "reviewer": rv.reviewer,
                "notes": rv.review_notes,
            }
            for rv in reviews
            if rv.verification_status == "verified"
        ],
        "limitations": (
            "Shared indicators and deterministic rules do not establish common ownership "
            "or criminality. AI observations are unverified leads until human verification."
        ),
    }


def render_report_pdf_bytes(title: str, payload: dict[str, Any]) -> bytes:
    """Render a clean PDF report using reportlab without executing any external tools."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter
    y = height - 50

    def _line(text: str, font: str = "Helvetica", size: int = 10, step: int = 14) -> None:
        nonlocal y
        if y < 60:
            c.showPage()
            y = height - 50
        c.setFont(font, size)
        c.drawString(50, y, text[:105])
        y -= step

    # Polished dark cover header bar
    c.setFillColorRGB(0.04, 0.06, 0.09)
    c.rect(0, height - 92, width, 92, fill=1, stroke=0)
    c.setFillColorRGB(0.06, 0.73, 0.51)
    c.rect(0, height - 95, width, 3, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(50, height - 42, "AEGIS-X INVESTIGATION REPORT")
    c.setFillColorRGB(0.65, 0.75, 0.72)
    c.setFont("Helvetica", 9)
    c.drawString(50, height - 60, "Agentic Cyber Investigation & Digital Intelligence Ecosystem  |  DRAFT FOR HUMAN REVIEW")
    c.setFillColorRGB(0.1, 0.12, 0.15)
    y = height - 118

    _line(f"Title: {title}", "Helvetica-Bold", 11, 16)
    meta = payload.get("report_metadata", {})
    _line(f"Case Number: {meta.get('case_number', 'N/A')} | Status: {meta.get('status', 'draft')}")
    _line(f"Generated At: {meta.get('generated_at', '')}")
    _line(meta.get("review_notice", ""), "Helvetica-Oblique", 9, 20)

    facts = payload.get("observed_facts", {})
    _line("1. OBSERVED FACTS", "Helvetica-Bold", 12, 18)
    comp = facts.get("complaint")
    if comp:
        _line(f"Complaint: {comp.get('reference_number')} ({comp.get('category')})")
        _line(f"Summary: {str(comp.get('summary', ''))[:95]}")
    _line(f"Extracted Indicators: {len(facts.get('extracted_indicators', []))}")
    for ind in facts.get("extracted_indicators", [])[:15]:
        _line(f"  - [{ind.get('type')}] {ind.get('normalized_value')} ({ind.get('verification_status')})", size=9, step=12)

    _line(f"Evidence References: {len(facts.get('evidence_references', []))}", "Helvetica-Bold", 10, 16)
    for ev in facts.get("evidence_references", [])[:10]:
        _line(f"  - {ev.get('title')} | SHA-256: {str(ev.get('sha256_hash', ''))[:20]}...", size=9, step=12)

    _line("2. RISK ASSESSMENTS", "Helvetica-Bold", 12, 18)
    for ra in payload.get("risk_assessments", [])[:5]:
        _line(f"  - {ra.get('risk_category')}: {ra.get('risk_level')} — {str(ra.get('explanation', ''))[:70]}", size=9, step=12)

    _line("3. AI OBSERVATIONS (UNVERIFIED LEADS)", "Helvetica-Bold", 12, 18)
    for obs in payload.get("ai_observations", [])[:10]:
        _line(f"  - {obs.get('agent')} [{obs.get('review_decision')}]: {str(obs.get('summary', ''))[:70]}", size=9, step=12)

    _line("4. LIMITATIONS & DISCLAIMER", "Helvetica-Bold", 12, 18)
    _line(str(payload.get("limitations", ""))[:100], "Helvetica-Oblique", 9, 14)

    c.save()
    return buf.getvalue()
