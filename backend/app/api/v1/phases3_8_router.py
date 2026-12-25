"""Phases 3-8 API router: Multi-Agent Workflows, Threat Graph, Memory, Reports, Custody, Patrolling, Predictive Intel, Audit, Tasks, and Unified Dashboard."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.ollama_client import OllamaAdapter
from app.agents.provider import get_ai_provider_status
from app.core.config import get_settings
from app.core.security import require_roles
from app.database.session import get_db_session
from app.intelligence.graph_service import build_threat_graph
from app.intelligence.payment_intelligence import PAYMENT_INDICATOR_TYPES
from app.intelligence.predictive_service import compute_trends_and_forecast
from app.intelligence.processor import get_shared_complaint_counts
from app.models.audit import AuditEvent
from app.models.investigation import (
    Complaint,
    Indicator,
    Investigation,
    Report,
)
from app.models.phase2 import (
    EvidenceRecord,
    ExplainableRiskAssessment,
    WebsiteInspection,
)
from app.models.phases3_8 import (
    AgentFindingReview,
    AgentWorkflowRun,
    BackgroundTaskRecord,
    IntelligenceMemoryEntry,
    MonitoringProfile,
    SecurityAlert,
)
from app.services.report_service import (
    build_investigation_timeline,
    build_structured_report_payload,
    render_report_pdf_bytes,
)
from app.workflows.phase3_orchestrator import execute_phase3_workflow

router = APIRouter()
MUTATION_ROLES = ("admin", "lead_investigator", "analyst")
APPROVAL_ROLES = ("admin", "lead_investigator")


def _actor(claims: dict) -> str:
    return str(claims.get("email") or claims.get("sub") or "authenticated_user")


# --- Request Schemas ---
class WorkflowRunRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=4000)
    investigation_id: uuid.UUID | None = None
    use_ollama: bool = False


class FindingReviewRequest(BaseModel):
    review_decision: str = Field(..., pattern="^(approved|rejected|revision_requested)$")
    verification_status: str = Field(default="unverified", pattern="^(verified|unverified)$")
    review_notes: str = Field(default="", max_length=2000)


class MemoryCreateRequest(BaseModel):
    entry_type: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=255)
    content: str = Field(..., min_length=2, max_length=4000)
    source_reference: str = Field(..., min_length=2, max_length=255)
    is_verified: bool = False
    tags: list[str] = Field(default_factory=list)
    investigation_id: uuid.UUID | None = None
    indicator_id: uuid.UUID | None = None


class CustodyTransferRequest(BaseModel):
    recipient: str = Field(..., min_length=2, max_length=128)
    reason: str = Field(..., min_length=2, max_length=512)


class ReportGenerateRequest(BaseModel):
    investigation_id: uuid.UUID
    title: str | None = None


class MonitoringProfileCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    approved_source: str = Field(..., min_length=2, max_length=512)
    source_type: str = Field(
        default="approved_domain",
        pattern="^(public_feed|approved_domain|official_advisory|internal_dataset)$",
    )
    schedule_label: str = Field(default="manual", max_length=64)
    reliability_rating: str = Field(
        default="unverified", pattern="^(high|medium|low|unverified)$"
    )
    notes: str | None = None


class MonitoringStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(active|paused|stopped)$")


class AlertCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=2, max_length=2000)
    severity: str = Field(
        default="medium", pattern="^(informational|low|medium|high|critical)$"
    )
    source_reference: str = Field(..., min_length=2, max_length=255)
    dedup_key: str | None = None
    assigned_to: str | None = None


class AlertTransitionRequest(BaseModel):
    action: str = Field(..., pattern="^(acknowledge|resolve)$")
    resolution_notes: str | None = None


# ==================== PHASE 3: MULTI-AGENT ENGINE ====================
@router.get("/agents/provider/status", tags=["Agents"])
async def get_provider_status() -> dict[str, Any]:
    """Return accurate, redacted status of NVIDIA NIM, Ollama, and deterministic fallback."""
    return await get_ai_provider_status()


@router.get("/agents/ollama/status", tags=["Agents"])
async def get_ollama_status() -> dict[str, Any]:
    return await OllamaAdapter().check_health()


@router.post("/agents/workflows/run", tags=["Agents"])
async def run_agent_workflow(
    payload: WorkflowRunRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict[str, Any]:
    run = await execute_phase3_workflow(
        db=db,
        prompt=payload.prompt,
        started_by=_actor(claims),
        investigation_id=payload.investigation_id,
        use_ollama=payload.use_ollama,
    )
    reviews = (
        await db.execute(
            select(AgentFindingReview).where(AgentFindingReview.workflow_run_id == run.id)
        )
    ).scalars().all()
    return _serialize_workflow_run(run, reviews)


@router.get("/agents/workflows", tags=["Agents"])
async def list_agent_workflows(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict[str, Any]]:
    runs = (
        await db.execute(
            select(AgentWorkflowRun)
            .order_by(AgentWorkflowRun.started_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    items = []
    for run in runs:
        reviews = (
            await db.execute(
                select(AgentFindingReview).where(
                    AgentFindingReview.workflow_run_id == run.id
                )
            )
        ).scalars().all()
        items.append(_serialize_workflow_run(run, reviews))
    return items


@router.get("/agents/workflows/{run_id}", tags=["Agents"])
async def get_agent_workflow(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    run = (
        await db.execute(select(AgentWorkflowRun).where(AgentWorkflowRun.id == run_id))
    ).scalars().first()
    if run is None:
        raise HTTPException(status_code=404, detail="Workflow run not found.")
    reviews = (
        await db.execute(
            select(AgentFindingReview).where(AgentFindingReview.workflow_run_id == run.id)
        )
    ).scalars().all()
    return _serialize_workflow_run(run, reviews)


@router.get("/agents/stream/{run_id}", tags=["Agents"])
async def stream_agent_workflow(
    run_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    """Server-Sent Events snapshot stream for an agent workflow run."""
    run = (
        await db.execute(select(AgentWorkflowRun).where(AgentWorkflowRun.id == run_id))
    ).scalars().first()
    if run is None:
        raise HTTPException(status_code=404, detail="Workflow run not found.")
    reviews = (
        await db.execute(
            select(AgentFindingReview).where(AgentFindingReview.workflow_run_id == run.id)
        )
    ).scalars().all()
    payload = _serialize_workflow_run(run, reviews)

    async def _gen():
        yield f"data: {json.dumps(payload, default=str)}\n\n"

    return StreamingResponse(_gen(), media_type="text/event-stream")


@router.post("/agents/reviews/{review_id}/decision", tags=["Agents"])
async def review_agent_finding(
    review_id: uuid.UUID,
    payload: FindingReviewRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict[str, Any]:
    rev = (
        await db.execute(
            select(AgentFindingReview).where(AgentFindingReview.id == review_id)
        )
    ).scalars().first()
    if rev is None:
        raise HTTPException(status_code=404, detail="Finding review record not found.")

    actor = _actor(claims)
    rev.review_decision = payload.review_decision
    rev.verification_status = payload.verification_status
    rev.review_notes = payload.review_notes
    rev.reviewer = actor
    rev.reviewed_at = datetime.now(timezone.utc)

    db.add(
        AuditEvent(
            action="agent_finding.reviewed",
            resource_type="agent_finding_review",
            resource_id=str(rev.id),
            outcome="success",
            details=f"Decision '{rev.review_decision}' ({rev.verification_status}) by {actor}.",
        )
    )
    await db.commit()
    return {
        "id": str(rev.id),
        "agent_name": rev.agent_name,
        "review_decision": rev.review_decision,
        "verification_status": rev.verification_status,
        "reviewer": rev.reviewer,
        "review_notes": rev.review_notes,
        "reviewed_at": rev.reviewed_at.isoformat() if rev.reviewed_at else None,
    }


def _serialize_workflow_run(
    run: AgentWorkflowRun,
    reviews: list[AgentFindingReview],
) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "investigation_id": str(run.investigation_id) if run.investigation_id else None,
        "status": run.status,
        "inference_backend": run.inference_backend,
        "prompt": run.prompt,
        "memory": (run.state_json or {}).get("memory", {}),
        "handoffs": run.handoffs_json or [],
        "errors": run.errors_json or [],
        "started_by": run.started_by,
        "started_at": run.started_at.isoformat(),
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "reviews": [
            {
                "id": str(r.id),
                "agent_role": r.agent_role,
                "agent_name": r.agent_name,
                "finding_summary": r.finding_summary,
                "verification_status": r.verification_status,
                "review_decision": r.review_decision,
                "reviewer": r.reviewer,
                "review_notes": r.review_notes,
                "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
            }
            for r in reviews
        ],
    }


# ==================== PHASE 4: THREAT GRAPH & INTELLIGENCE MEMORY ====================
@router.get("/threat-graph", tags=["Threat Graph"])
async def get_threat_graph(
    investigation_id: uuid.UUID | None = Query(None),
    complaint_id: uuid.UUID | None = Query(None),
    node_types: str | None = Query(None),
    search: str | None = Query(None),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    types_set = (
        {t.strip() for t in node_types.split(",") if t.strip()}
        if node_types
        else None
    )
    return await build_threat_graph(
        db=db,
        investigation_id=investigation_id,
        complaint_id=complaint_id,
        node_types=types_set,
        search=search,
    )


@router.post(
    "/intelligence-memory",
    status_code=status.HTTP_201_CREATED,
    tags=["Intelligence Memory"],
)
async def create_memory_entry(
    payload: MemoryCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict[str, Any]:
    actor = _actor(claims)
    entry = IntelligenceMemoryEntry(
        entry_type=payload.entry_type,
        title=payload.title.strip(),
        content=payload.content.strip(),
        source_reference=payload.source_reference.strip(),
        is_verified=payload.is_verified,
        tags_json=payload.tags,
        investigation_id=payload.investigation_id,
        indicator_id=payload.indicator_id,
        created_by=actor,
    )
    db.add(entry)
    await db.flush()
    db.add(
        AuditEvent(
            action="intelligence_memory.created",
            resource_type="intelligence_memory",
            resource_id=str(entry.id),
            outcome="success",
            details=f"Memory '{entry.title}' (verified={entry.is_verified}).",
        )
    )
    await db.commit()
    return _serialize_memory(entry)


@router.get("/intelligence-memory", tags=["Intelligence Memory"])
async def list_memory_entries(
    search: str | None = Query(None),
    entry_type: str | None = Query(None),
    verified_only: bool = Query(False),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict[str, Any]]:
    stmt = select(IntelligenceMemoryEntry)
    if entry_type:
        stmt = stmt.where(IntelligenceMemoryEntry.entry_type == entry_type)
    if verified_only:
        stmt = stmt.where(IntelligenceMemoryEntry.is_verified.is_(True))
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                IntelligenceMemoryEntry.title.ilike(term),
                IntelligenceMemoryEntry.content.ilike(term),
            )
        )
    rows = (
        await db.execute(stmt.order_by(IntelligenceMemoryEntry.created_at.desc()).limit(100))
    ).scalars().all()
    return [_serialize_memory(r) for r in rows]


def _serialize_memory(r: IntelligenceMemoryEntry) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "entry_type": r.entry_type,
        "title": r.title,
        "content": r.content,
        "source_reference": r.source_reference,
        "is_verified": r.is_verified,
        "tags": r.tags_json or [],
        "investigation_id": str(r.investigation_id) if r.investigation_id else None,
        "created_by": r.created_by,
        "created_at": r.created_at.isoformat(),
    }


# ==================== PHASE 5: TIMELINE, CUSTODY, VIEWER & REPORTS ====================
@router.get("/investigations/{investigation_id}/timeline", tags=["Investigations"])
async def get_investigation_timeline(
    investigation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> list[dict[str, Any]]:
    return await build_investigation_timeline(db, investigation_id)


@router.post("/evidence/{evidence_id}/transfer", tags=["Evidence Vault"])
async def transfer_evidence_custody(
    evidence_id: uuid.UUID,
    payload: CustodyTransferRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict[str, Any]:
    ev = (
        await db.execute(select(EvidenceRecord).where(EvidenceRecord.id == evidence_id))
    ).scalars().first()
    if ev is None:
        raise HTTPException(status_code=404, detail="Evidence record not found.")

    actor = _actor(claims)
    now_iso = datetime.now(timezone.utc).isoformat()
    log = list(ev.custody_log_json or [])
    log.append(
        {
            "timestamp": now_iso,
            "actor": actor,
            "action": "custody.transferred",
            "recipient": payload.recipient.strip(),
            "reason": payload.reason.strip(),
            "sha256_hash": ev.sha256_hash,
        }
    )
    ev.custody_log_json = log
    db.add(
        AuditEvent(
            action="evidence.custody_transferred",
            resource_type="evidence_record",
            resource_id=str(ev.id),
            outcome="success",
            details=f"Transferred to '{payload.recipient}' by {actor}.",
        )
    )
    await db.commit()
    return {"evidence_id": str(ev.id), "custody_log": ev.custody_log_json}


@router.get("/evidence/{evidence_id}/content", tags=["Evidence Vault"])
async def view_evidence_content(
    evidence_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    ev = (
        await db.execute(select(EvidenceRecord).where(EvidenceRecord.id == evidence_id))
    ).scalars().first()
    if ev is None:
        raise HTTPException(status_code=404, detail="Evidence record not found.")

    headers = {"X-Content-Type-Options": "nosniff"}
    if not ev.stored_filename:
        return Response(
            content=json.dumps(ev.metadata_json or {}, indent=2),
            media_type="application/json",
            headers=headers,
        )

    settings = get_settings()
    storage_dir = Path(settings.evidence_storage_dir).resolve()
    target = (storage_dir / ev.stored_filename).resolve()
    if storage_dir not in target.parents or not target.exists():
        raise HTTPException(status_code=404, detail="Evidence artifact file missing.")
    return Response(
        content=target.read_bytes(),
        media_type=ev.mime_type or "application/octet-stream",
        headers=headers,
    )


@router.post("/reports/generate", status_code=status.HTTP_201_CREATED, tags=["Reports"])
async def generate_report(
    payload: ReportGenerateRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict[str, Any]:
    inv = (
        await db.execute(
            select(Investigation).where(Investigation.id == payload.investigation_id)
        )
    ).scalars().first()
    if inv is None:
        raise HTTPException(status_code=404, detail="Investigation not found.")

    actor = _actor(claims)
    structured = await build_structured_report_payload(db, inv)
    title = (payload.title or f"Draft Report — {inv.case_number}").strip()
    report = Report(
        title=title,
        report_type="investigation_draft",
        status="draft",
        content_markdown=json.dumps(structured, indent=2),
        generated_by=actor,
        investigation_id=inv.id,
    )
    db.add(report)
    await db.flush()
    db.add(
        AuditEvent(
            action="report.generated",
            resource_type="report",
            resource_id=str(report.id),
            outcome="success",
            details=f"Draft report generated for case {inv.case_number}.",
        )
    )
    await db.commit()
    return _serialize_report(report)


@router.get("/reports", tags=["Reports"])
async def list_reports(
    db: AsyncSession = Depends(get_db_session),
) -> list[dict[str, Any]]:
    rows = (
        await db.execute(select(Report).order_by(Report.created_at.desc()).limit(100))
    ).scalars().all()
    return [_serialize_report(r) for r in rows]


@router.get("/reports/{report_id}", tags=["Reports"])
async def get_report(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    rep = (await db.execute(select(Report).where(Report.id == report_id))).scalars().first()
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    return _serialize_report(rep)


@router.get("/reports/{report_id}/download", tags=["Reports"])
async def download_report(
    report_id: uuid.UUID,
    format: str = Query("pdf", pattern="^(pdf|json)$"),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    rep = (await db.execute(select(Report).where(Report.id == report_id))).scalars().first()
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found.")

    if format == "json":
        return Response(
            content=rep.content_markdown,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="aegis-report-{rep.id}.json"'},
        )
    try:
        parsed = json.loads(rep.content_markdown)
    except Exception:
        parsed = {"report_metadata": {"title": rep.title, "status": rep.status}}
    pdf_bytes = render_report_pdf_bytes(rep.title, parsed)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="aegis-report-{rep.id}.pdf"'},
    )


@router.post("/reports/{report_id}/approve", tags=["Reports"])
async def approve_report(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*APPROVAL_ROLES)),
) -> dict[str, Any]:
    rep = (await db.execute(select(Report).where(Report.id == report_id))).scalars().first()
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    rep.status = "approved"
    db.add(
        AuditEvent(
            action="report.approved",
            resource_type="report",
            resource_id=str(rep.id),
            outcome="success",
            details=f"Report approved by {_actor(claims)}.",
        )
    )
    await db.commit()
    return _serialize_report(rep)


def _serialize_report(rep: Report) -> dict[str, Any]:
    try:
        payload = json.loads(rep.content_markdown)
    except Exception:
        payload = {}
    return {
        "id": str(rep.id),
        "title": rep.title,
        "report_type": rep.report_type,
        "status": rep.status,
        "generated_by": rep.generated_by,
        "investigation_id": str(rep.investigation_id),
        "payload": payload,
        "created_at": rep.created_at.isoformat(),
    }


# ==================== PHASE 6: PATROLLING, ALERTS & PREDICTIVE INTEL ====================
@router.post(
    "/monitoring/profiles",
    status_code=status.HTTP_201_CREATED,
    tags=["Cyber Patrolling"],
)
async def create_monitoring_profile(
    payload: MonitoringProfileCreate,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict[str, Any]:
    actor = _actor(claims)
    prof = MonitoringProfile(
        name=payload.name.strip(),
        approved_source=payload.approved_source.strip(),
        source_type=payload.source_type,
        schedule_label=payload.schedule_label,
        status="active",
        reliability_rating=payload.reliability_rating,
        notes=payload.notes,
        created_by=actor,
    )
    db.add(prof)
    await db.flush()
    db.add(
        AuditEvent(
            action="monitoring_profile.created",
            resource_type="monitoring_profile",
            resource_id=str(prof.id),
            outcome="success",
            details=f"Approved source '{prof.approved_source}' registered by {actor}.",
        )
    )
    await db.commit()
    return _serialize_profile(prof)


@router.get("/monitoring/profiles", tags=["Cyber Patrolling"])
async def list_monitoring_profiles(
    db: AsyncSession = Depends(get_db_session),
) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(MonitoringProfile).order_by(MonitoringProfile.created_at.desc())
        )
    ).scalars().all()
    return [_serialize_profile(r) for r in rows]


@router.post("/monitoring/profiles/{profile_id}/status", tags=["Cyber Patrolling"])
async def update_monitoring_status(
    profile_id: uuid.UUID,
    payload: MonitoringStatusRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict[str, Any]:
    prof = (
        await db.execute(
            select(MonitoringProfile).where(MonitoringProfile.id == profile_id)
        )
    ).scalars().first()
    if prof is None:
        raise HTTPException(status_code=404, detail="Monitoring profile not found.")
    prof.status = payload.status
    db.add(
        AuditEvent(
            action="monitoring_profile.status_changed",
            resource_type="monitoring_profile",
            resource_id=str(prof.id),
            outcome="success",
            details=f"Status set to '{prof.status}' by {_actor(claims)}.",
        )
    )
    await db.commit()
    return _serialize_profile(prof)


def _serialize_profile(p: MonitoringProfile) -> dict[str, Any]:
    return {
        "id": str(p.id),
        "name": p.name,
        "approved_source": p.approved_source,
        "source_type": p.source_type,
        "schedule_label": p.schedule_label,
        "status": p.status,
        "reliability_rating": p.reliability_rating,
        "collection_count": p.collection_count,
        "notes": p.notes,
        "created_by": p.created_by,
        "created_at": p.created_at.isoformat(),
    }


@router.post("/alerts", status_code=status.HTTP_201_CREATED, tags=["Alerts"])
async def create_alert(
    payload: AlertCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict[str, Any]:
    if payload.dedup_key:
        existing = (
            await db.execute(
                select(SecurityAlert).where(SecurityAlert.dedup_key == payload.dedup_key)
            )
        ).scalars().first()
        if existing:
            return _serialize_alert(existing)

    alert = SecurityAlert(
        title=payload.title.strip(),
        description=payload.description.strip(),
        severity=payload.severity,
        status="open",
        source_reference=payload.source_reference.strip(),
        dedup_key=payload.dedup_key,
        assigned_to=payload.assigned_to,
    )
    db.add(alert)
    await db.flush()
    db.add(
        AuditEvent(
            action="alert.created",
            resource_type="security_alert",
            resource_id=str(alert.id),
            outcome="success",
            details=f"Alert '{alert.title}' ({alert.severity}) created by {_actor(claims)}.",
        )
    )
    await db.commit()
    return _serialize_alert(alert)


@router.get("/alerts", tags=["Alerts"])
async def list_alerts(
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict[str, Any]]:
    stmt = select(SecurityAlert)
    if status_filter:
        stmt = stmt.where(SecurityAlert.status == status_filter)
    rows = (
        await db.execute(stmt.order_by(SecurityAlert.created_at.desc()).limit(100))
    ).scalars().all()
    return [_serialize_alert(r) for r in rows]


@router.post("/alerts/{alert_id}/transition", tags=["Alerts"])
async def transition_alert(
    alert_id: uuid.UUID,
    payload: AlertTransitionRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict[str, Any]:
    alert = (
        await db.execute(select(SecurityAlert).where(SecurityAlert.id == alert_id))
    ).scalars().first()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    actor = _actor(claims)
    if payload.action == "acknowledge":
        alert.status = "acknowledged"
        alert.acknowledged_by = actor
    else:
        alert.status = "resolved"
        alert.resolved_by = actor
        alert.resolution_notes = payload.resolution_notes
    db.add(
        AuditEvent(
            action=f"alert.{payload.action}d",
            resource_type="security_alert",
            resource_id=str(alert.id),
            outcome="success",
            details=f"Alert {payload.action}d by {actor}.",
        )
    )
    await db.commit()
    return _serialize_alert(alert)


def _serialize_alert(a: SecurityAlert) -> dict[str, Any]:
    return {
        "id": str(a.id),
        "title": a.title,
        "description": a.description,
        "severity": a.severity,
        "status": a.status,
        "source_reference": a.source_reference,
        "assigned_to": a.assigned_to,
        "acknowledged_by": a.acknowledged_by,
        "resolved_by": a.resolved_by,
        "resolution_notes": a.resolution_notes,
        "created_at": a.created_at.isoformat(),
    }


@router.get("/predictive/trends", tags=["Predictive Intelligence"])
async def get_predictive_trends(
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    return await compute_trends_and_forecast(db)


# ==================== PHASE 7 & 8: UNIFIED DASHBOARD, AUDIT & TASKS ====================
@router.get("/dashboard/unified", tags=["Dashboard"])
async def get_unified_dashboard(
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    total_complaints = (await db.execute(select(func.count()).select_from(Complaint))).scalar_one()
    active_investigations = (
        await db.execute(
            select(func.count()).select_from(Investigation).where(Investigation.status != "closed")
        )
    ).scalar_one()
    total_indicators = (await db.execute(select(func.count()).select_from(Indicator))).scalar_one()
    total_inspections = (
        await db.execute(select(func.count()).select_from(WebsiteInspection))
    ).scalar_one()
    pay_ids = (
        await db.execute(
            select(Indicator.id).where(Indicator.indicator_type.in_(PAYMENT_INDICATOR_TYPES))
        )
    ).scalars().all()
    pay_counts = await get_shared_complaint_counts(db, list(pay_ids))
    total_evidence = (await db.execute(select(func.count()).select_from(EvidenceRecord))).scalar_one()
    pending_approvals = (
        await db.execute(
            select(func.count())
            .select_from(AgentFindingReview)
            .where(AgentFindingReview.review_decision == "pending")
        )
    ).scalar_one()
    total_runs = (
        await db.execute(select(func.count()).select_from(AgentWorkflowRun))
    ).scalar_one()
    total_risks = (
        await db.execute(select(func.count()).select_from(ExplainableRiskAssessment))
    ).scalar_one()
    active_monitors = (
        await db.execute(
            select(func.count())
            .select_from(MonitoringProfile)
            .where(MonitoringProfile.status == "active")
        )
    ).scalar_one()
    recent_audits = (
        await db.execute(select(AuditEvent).order_by(AuditEvent.occurred_at.desc()).limit(10))
    ).scalars().all()

    graph_summary = (await build_threat_graph(db)).get("analytics", {})
    return {
        "source": "real",
        "metrics": {
            "total_complaints": total_complaints,
            "active_investigations": active_investigations,
            "indicators_extracted": total_indicators,
            "related_complaint_clusters": graph_summary.get("connected_complaint_groups", 0),
            "website_inspections": total_inspections,
            "payment_indicators": len(pay_ids),
            "shared_payment_indicators": sum(1 for v in pay_counts.values() if v > 1),
            "evidence_records": total_evidence,
            "pending_approvals": pending_approvals,
            "agent_workflow_runs": total_runs,
            "risk_assessments": total_risks,
            "active_monitoring_profiles": active_monitors,
        },
        "recent_audit_events": [
            {
                "id": str(a.id),
                "action": a.action,
                "resource_type": a.resource_type,
                "outcome": a.outcome,
                "details": a.details,
                "occurred_at": a.occurred_at.isoformat(),
            }
            for a in recent_audits
        ],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/audit/events", tags=["Audit"])
async def list_audit_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    action: str | None = Query(None),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    stmt = select(AuditEvent)
    cnt = select(func.count()).select_from(AuditEvent)
    if action:
        term = f"%{action.strip()}%"
        stmt = stmt.where(AuditEvent.action.ilike(term))
        cnt = cnt.where(AuditEvent.action.ilike(term))
    total = (await db.execute(cnt)).scalar_one()
    rows = (
        await db.execute(
            stmt.order_by(AuditEvent.occurred_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": str(a.id),
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "outcome": a.outcome,
                "details": a.details,
                "occurred_at": a.occurred_at.isoformat(),
            }
            for a in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/tasks", tags=["Background Tasks"])
async def list_background_tasks(
    db: AsyncSession = Depends(get_db_session),
) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(BackgroundTaskRecord)
            .order_by(BackgroundTaskRecord.started_at.desc())
            .limit(50)
        )
    ).scalars().all()
    return [
        {
            "id": str(t.id),
            "task_type": t.task_type,
            "execution_mode": t.execution_mode,
            "status": t.status,
            "attempts": t.attempts,
            "error_message": t.error_message,
            "started_at": t.started_at.isoformat(),
            "completed_at": t.completed_at.isoformat() if t.completed_at else None,
        }
        for t in rows
    ]
