"""Phase 2 API endpoints: Website Intelligence, Payment Intelligence, Evidence Vault, Risk Assessments."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import require_roles
from app.database.session import get_db_session
from app.evidence.evidence_service import (
    compute_sha256_json,
    store_evidence_file,
    verify_stored_evidence_file,
)
from app.intelligence.payment_intelligence import PAYMENT_INDICATOR_TYPES
from app.intelligence.processor import get_shared_complaint_counts
from app.intelligence.risk_assessor import assess_risk_deterministically
from app.intelligence.website_inspector import inspect_website_safely
from app.models.audit import AuditEvent
from app.models.investigation import Complaint, ComplaintIndicator, Indicator
from app.models.phase2 import (
    EvidenceRecord,
    ExplainableRiskAssessment,
    WebsiteInspection,
)
from app.schemas.phase1 import (
    IndicatorListResponse,
    IndicatorSummary,
    RelatedComplaintItem,
    RelatedComplaintsResponse,
)
from app.schemas.phase2 import (
    EvidenceListResponse,
    EvidenceRecordResponse,
    EvidenceVerifyResponse,
    Phase2DashboardStats,
    RiskAssessmentCreateRequest,
    RiskAssessmentListResponse,
    RiskAssessmentResponse,
    WebsiteHistoryResponse,
    WebsiteInspectRequest,
    WebsiteInspectionResponse,
)

router = APIRouter()
MUTATION_ROLES = ("admin", "lead_investigator", "analyst")


def _actor(claims: dict) -> str:
    return str(claims.get("email") or claims.get("sub") or "authenticated_user")


def _to_inspection_resp(rec: WebsiteInspection) -> WebsiteInspectionResponse:
    return WebsiteInspectionResponse(
        id=rec.id,
        indicator_id=rec.indicator_id,
        investigation_id=rec.investigation_id,
        submitted_url=rec.submitted_url,
        normalized_url=rec.normalized_url,
        hostname=rec.hostname,
        scheme=rec.scheme,
        status=rec.status,
        http_status_code=rec.http_status_code,
        final_url=rec.final_url,
        redirect_chain=rec.redirect_chain_json or [],
        response_headers=rec.response_headers_json or {},
        response_size_bytes=rec.response_size_bytes,
        page_title=rec.page_title,
        observable_characteristics=rec.observable_characteristics_json or {},
        suspicious_patterns=rec.suspicious_patterns_json or [],
        verification_status=rec.verification_status,
        error_detail=rec.error_detail,
        requested_by=rec.requested_by,
        inspected_at=rec.inspected_at,
    )


def _to_evidence_resp(ev: EvidenceRecord) -> EvidenceRecordResponse:
    return EvidenceRecordResponse(
        id=ev.id,
        title=ev.title,
        evidence_type=ev.evidence_type,
        source_reference=ev.source_reference,
        collection_method=ev.collection_method,
        sha256_hash=ev.sha256_hash,
        original_filename=ev.original_filename,
        file_size_bytes=ev.file_size_bytes,
        mime_type=ev.mime_type,
        metadata_json=ev.metadata_json or {},
        custody_log=ev.custody_log_json or [],
        is_immutable=ev.is_immutable,
        verification_status=ev.verification_status,
        investigation_id=ev.investigation_id,
        complaint_id=ev.complaint_id,
        website_inspection_id=ev.website_inspection_id,
        collected_by=ev.collected_by,
        collected_at=ev.collected_at,
    )


def _to_risk_resp(ra: ExplainableRiskAssessment) -> RiskAssessmentResponse:
    return RiskAssessmentResponse(
        id=ra.id,
        investigation_id=ra.investigation_id,
        complaint_id=ra.complaint_id,
        indicator_id=ra.indicator_id,
        risk_category=ra.risk_category,
        risk_level=ra.risk_level,
        supporting_indicators=ra.supporting_indicators_json or [],
        evidence_references=ra.evidence_references_json or [],
        triggered_rules=ra.triggered_rules_json or [],
        explanation=ra.explanation,
        confidence_limitations=ra.confidence_limitations,
        verification_status=ra.verification_status,
        assessed_by=ra.assessed_by,
        assessed_at=ra.assessed_at,
    )


# --- Website Intelligence ---
@router.post(
    "/website-intelligence/inspect",
    response_model=WebsiteInspectionResponse,
    tags=["Website Intelligence"],
)
async def request_website_inspection(
    payload: WebsiteInspectRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> WebsiteInspectionResponse:
    """Validate and passively inspect a public HTTP/HTTPS URL (SSRF-protected)."""
    actor = _actor(claims)
    result = await inspect_website_safely(payload.url, actor=actor)

    rec = WebsiteInspection(
        indicator_id=payload.indicator_id,
        investigation_id=payload.investigation_id,
        submitted_url=result.submitted_url,
        normalized_url=result.normalized_url,
        hostname=result.hostname,
        scheme=result.scheme,
        status=result.status,
        http_status_code=result.http_status_code,
        final_url=result.final_url,
        redirect_chain_json=result.redirect_chain,
        response_headers_json=result.response_headers,
        response_size_bytes=result.response_size_bytes,
        page_title=result.page_title,
        observable_characteristics_json=result.observable_characteristics,
        suspicious_patterns_json=result.suspicious_patterns,
        verification_status="unverified_observation",
        error_detail=result.error_detail,
        requested_by=actor,
        inspected_at=datetime.now(timezone.utc),
    )
    db.add(rec)
    await db.flush()

    db.add(
        AuditEvent(
            action="website_inspection.requested",
            resource_type="website_inspection",
            resource_id=str(rec.id),
            outcome="success" if rec.status in ("completed", "disabled") else rec.status,
            details=f"Inspection for '{rec.hostname or rec.submitted_url}' finished with status '{rec.status}'.",
            metadata_json={"requested_by": actor},
        )
    )
    await db.commit()
    return _to_inspection_resp(rec)


@router.get(
    "/website-intelligence/history",
    response_model=WebsiteHistoryResponse,
    tags=["Website Intelligence"],
)
async def get_website_inspection_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db_session),
) -> WebsiteHistoryResponse:
    settings = get_settings()
    stmt = select(WebsiteInspection)
    cnt_stmt = select(func.count()).select_from(WebsiteInspection)
    if status_filter:
        stmt = stmt.where(WebsiteInspection.status == status_filter)
        cnt_stmt = cnt_stmt.where(WebsiteInspection.status == status_filter)

    total = (await db.execute(cnt_stmt)).scalar_one()
    rows = (
        await db.execute(
            stmt.order_by(WebsiteInspection.inspected_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return WebsiteHistoryResponse(
        items=[_to_inspection_resp(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        live_inspection_enabled=settings.website_inspection_enabled,
    )


@router.get(
    "/website-intelligence/{inspection_id}",
    response_model=WebsiteInspectionResponse,
    tags=["Website Intelligence"],
)
async def get_website_inspection(
    inspection_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> WebsiteInspectionResponse:
    rec = (
        await db.execute(
            select(WebsiteInspection).where(WebsiteInspection.id == inspection_id)
        )
    ).scalars().first()
    if rec is None:
        raise HTTPException(status_code=404, detail="Website inspection record not found.")
    return _to_inspection_resp(rec)


# --- Payment Intelligence ---
@router.get(
    "/payment-intelligence/indicators",
    response_model=IndicatorListResponse,
    tags=["Payment Intelligence"],
)
async def list_payment_indicators(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    indicator_type: str | None = Query(None),
    search: str | None = Query(None),
    shared_only: bool = Query(False),
    db: AsyncSession = Depends(get_db_session),
) -> IndicatorListResponse:
    """List normalized UPI IDs and payment references across ingested complaints."""
    stmt = select(Indicator).where(Indicator.indicator_type.in_(PAYMENT_INDICATOR_TYPES))
    if indicator_type in PAYMENT_INDICATOR_TYPES:
        stmt = stmt.where(Indicator.indicator_type == indicator_type)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Indicator.normalized_value.ilike(term),
                Indicator.original_value.ilike(term),
            )
        )

    rows = (
        await db.execute(stmt.order_by(Indicator.extracted_at.desc()))
    ).scalars().all()
    counts = await get_shared_complaint_counts(db, [i.id for i in rows])
    if shared_only:
        rows = [i for i in rows if counts.get(i.id, 0) > 1]

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]

    items = [
        IndicatorSummary(
            id=i.id,
            indicator_type=i.indicator_type,
            original_value=i.original_value or i.value,
            normalized_value=i.normalized_value or i.value,
            validation_status=i.validation_status,
            verification_status=i.verification_status,
            extraction_method=i.extraction_method,
            confidence_score=i.confidence_score,
            related_complaint_count=counts.get(i.id, 0),
            extracted_at=i.extracted_at,
        )
        for i in page_rows
    ]
    return IndicatorListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/payment-intelligence/indicators/{indicator_id}/related-complaints",
    response_model=RelatedComplaintsResponse,
    tags=["Payment Intelligence"],
)
async def get_payment_indicator_related_complaints(
    indicator_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> RelatedComplaintsResponse:
    ind = (
        await db.execute(
            select(Indicator).where(
                Indicator.id == indicator_id,
                Indicator.indicator_type.in_(PAYMENT_INDICATOR_TYPES),
            )
        )
    ).scalars().first()
    if ind is None:
        raise HTTPException(status_code=404, detail="Payment indicator not found.")

    counts = await get_shared_complaint_counts(db, [ind.id])
    rows = (
        await db.execute(
            select(ComplaintIndicator, Complaint)
            .join(Complaint, ComplaintIndicator.complaint_id == Complaint.id)
            .where(ComplaintIndicator.indicator_id == ind.id)
            .order_by(Complaint.created_at.desc())
        )
    ).all()

    return RelatedComplaintsResponse(
        indicator=IndicatorSummary(
            id=ind.id,
            indicator_type=ind.indicator_type,
            original_value=ind.original_value or ind.value,
            normalized_value=ind.normalized_value or ind.value,
            validation_status=ind.validation_status,
            verification_status=ind.verification_status,
            extraction_method=ind.extraction_method,
            confidence_score=ind.confidence_score,
            related_complaint_count=counts.get(ind.id, 0),
            extracted_at=ind.extracted_at,
        ),
        related_complaints=[
            RelatedComplaintItem(
                complaint_id=c.id,
                reference_number=c.reference_number,
                category=c.category,
                status=c.status,
                source_field=link.source_field,
                original_value=link.original_value,
                evidence_excerpt=link.evidence_excerpt,
                created_at=c.created_at,
            )
            for link, c in rows
        ],
    )


# --- Evidence Vault ---
@router.post(
    "/evidence",
    response_model=EvidenceRecordResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Evidence Vault"],
)
async def register_evidence(
    title: str = Form(..., min_length=2, max_length=255),
    evidence_type: str = Form("document"),
    source_reference: str = Form(..., min_length=2, max_length=255),
    collection_method: str = Form("manual_upload"),
    investigation_id: uuid.UUID | None = Form(None),
    complaint_id: uuid.UUID | None = Form(None),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> EvidenceRecordResponse:
    """Upload and register an immutable SHA-256 hashed evidence artifact."""
    content = await file.read()
    try:
        stored = store_evidence_file(file.filename or "evidence", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    actor = _actor(claims)
    now_iso = datetime.now(timezone.utc).isoformat()
    ev = EvidenceRecord(
        title=title.strip(),
        evidence_type=evidence_type,
        source_reference=source_reference.strip(),
        collection_method=collection_method,
        sha256_hash=stored.sha256_hash,
        original_filename=stored.original_filename,
        stored_filename=stored.stored_filename,
        file_size_bytes=stored.file_size_bytes,
        mime_type=file.content_type,
        metadata_json={"upload_verified": True},
        custody_log_json=[
            {
                "timestamp": now_iso,
                "actor": actor,
                "action": "evidence.registered",
                "sha256_hash": stored.sha256_hash,
            }
        ],
        is_immutable=True,
        verification_status="collected_unverified",
        investigation_id=investigation_id,
        complaint_id=complaint_id,
        collected_by=actor,
    )
    db.add(ev)
    await db.flush()

    db.add(
        AuditEvent(
            action="evidence.registered",
            resource_type="evidence_record",
            resource_id=str(ev.id),
            outcome="success",
            details=f"Registered '{ev.title}' (sha256: {ev.sha256_hash[:12]}...).",
            metadata_json={"collected_by": actor},
        )
    )
    await db.commit()
    return _to_evidence_resp(ev)


@router.post(
    "/evidence/from-inspection/{inspection_id}",
    response_model=EvidenceRecordResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Evidence Vault"],
)
async def preserve_inspection_as_evidence(
    inspection_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> EvidenceRecordResponse:
    """Snapshot a website inspection record into an immutable hashed evidence item."""
    rec = (
        await db.execute(
            select(WebsiteInspection).where(WebsiteInspection.id == inspection_id)
        )
    ).scalars().first()
    if rec is None:
        raise HTTPException(status_code=404, detail="Website inspection not found.")

    snapshot = {
        "inspection_id": str(rec.id),
        "normalized_url": rec.normalized_url,
        "hostname": rec.hostname,
        "status": rec.status,
        "http_status_code": rec.http_status_code,
        "redirect_chain": rec.redirect_chain_json,
        "response_headers": rec.response_headers_json,
        "suspicious_patterns": rec.suspicious_patterns_json,
        "inspected_at": rec.inspected_at.isoformat(),
    }
    digest = compute_sha256_json(snapshot)
    actor = _actor(claims)
    now_iso = datetime.now(timezone.utc).isoformat()

    ev = EvidenceRecord(
        title=f"Website Metadata: {rec.hostname or rec.submitted_url}",
        evidence_type="website_inspection",
        source_reference=f"website_inspection:{rec.id}",
        collection_method="passive_http_metadata",
        sha256_hash=digest,
        metadata_json=snapshot,
        custody_log_json=[
            {
                "timestamp": now_iso,
                "actor": actor,
                "action": "evidence.snapshot_created",
                "sha256_hash": digest,
            }
        ],
        is_immutable=True,
        verification_status="collected_unverified",
        investigation_id=rec.investigation_id,
        website_inspection_id=rec.id,
        collected_by=actor,
    )
    db.add(ev)
    await db.flush()

    db.add(
        AuditEvent(
            action="evidence.preserved_from_inspection",
            resource_type="evidence_record",
            resource_id=str(ev.id),
            outcome="success",
            details=f"Preserved inspection {rec.id} (sha256: {digest[:12]}...).",
        )
    )
    await db.commit()
    return _to_evidence_resp(ev)


@router.get("/evidence", response_model=EvidenceListResponse, tags=["Evidence Vault"])
async def list_evidence(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    evidence_type: str | None = Query(None),
    db: AsyncSession = Depends(get_db_session),
) -> EvidenceListResponse:
    stmt = select(EvidenceRecord)
    cnt = select(func.count()).select_from(EvidenceRecord)
    if evidence_type:
        stmt = stmt.where(EvidenceRecord.evidence_type == evidence_type)
        cnt = cnt.where(EvidenceRecord.evidence_type == evidence_type)
    total = (await db.execute(cnt)).scalar_one()
    rows = (
        await db.execute(
            stmt.order_by(EvidenceRecord.collected_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return EvidenceListResponse(
        items=[_to_evidence_resp(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/evidence/{evidence_id}",
    response_model=EvidenceRecordResponse,
    tags=["Evidence Vault"],
)
async def get_evidence_detail(
    evidence_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> EvidenceRecordResponse:
    ev = (
        await db.execute(select(EvidenceRecord).where(EvidenceRecord.id == evidence_id))
    ).scalars().first()
    if ev is None:
        raise HTTPException(status_code=404, detail="Evidence record not found.")
    return _to_evidence_resp(ev)


@router.get(
    "/evidence/{evidence_id}/verify",
    response_model=EvidenceVerifyResponse,
    tags=["Evidence Vault"],
)
async def verify_evidence_integrity(
    evidence_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> EvidenceVerifyResponse:
    ev = (
        await db.execute(select(EvidenceRecord).where(EvidenceRecord.id == evidence_id))
    ).scalars().first()
    if ev is None:
        raise HTTPException(status_code=404, detail="Evidence record not found.")

    if ev.stored_filename:
        ok, actual = verify_stored_evidence_file(ev.stored_filename, ev.sha256_hash)
        mode = "file_sha256"
    else:
        actual = compute_sha256_json(ev.metadata_json or {})
        ok = actual == ev.sha256_hash
        mode = "metadata_snapshot_sha256"

    return EvidenceVerifyResponse(
        evidence_id=ev.id,
        expected_sha256=ev.sha256_hash,
        actual_sha256=actual,
        integrity_verified=ok,
        verification_mode=mode,
    )


# --- Explainable Risk Assessments ---
@router.post(
    "/risk-assessments",
    response_model=RiskAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Risk Assessments"],
)
async def create_risk_assessment(
    payload: RiskAssessmentCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> RiskAssessmentResponse:
    supporting: list[dict] = []
    shared_count = 0
    if payload.complaint_id:
        links = (
            await db.execute(
                select(Indicator)
                .join(ComplaintIndicator, ComplaintIndicator.indicator_id == Indicator.id)
                .where(ComplaintIndicator.complaint_id == payload.complaint_id)
            )
        ).scalars().all()
        counts = await get_shared_complaint_counts(db, [i.id for i in links])
        for ind in links:
            sc = counts.get(ind.id, 1)
            if sc > 1:
                shared_count += 1
            supporting.append(
                {
                    "indicator_id": str(ind.id),
                    "type": ind.indicator_type,
                    "value": ind.normalized_value or ind.value,
                    "shared_complaints": sc,
                }
            )

    web_patterns: list[dict] = []
    if payload.website_inspection_id:
        wi = (
            await db.execute(
                select(WebsiteInspection).where(
                    WebsiteInspection.id == payload.website_inspection_id
                )
            )
        ).scalars().first()
        if wi:
            web_patterns = wi.suspicious_patterns_json or []

    ev_stmt = select(EvidenceRecord)
    if payload.investigation_id:
        ev_stmt = ev_stmt.where(EvidenceRecord.investigation_id == payload.investigation_id)
    elif payload.complaint_id:
        ev_stmt = ev_stmt.where(EvidenceRecord.complaint_id == payload.complaint_id)
    elif payload.website_inspection_id:
        ev_stmt = ev_stmt.where(
            EvidenceRecord.website_inspection_id == payload.website_inspection_id
        )
    else:
        ev_stmt = ev_stmt.where(False)

    ev_rows = (await db.execute(ev_stmt)).scalars().all()
    ev_refs = [
        {"evidence_id": str(e.id), "title": e.title, "sha256_prefix": e.sha256_hash[:12]}
        for e in ev_rows
    ]

    result = assess_risk_deterministically(
        risk_category=payload.risk_category,
        indicator_count=len(supporting),
        shared_indicator_count=shared_count,
        website_patterns=web_patterns,
        evidence_count=len(ev_refs),
    )
    actor = _actor(claims)
    ra = ExplainableRiskAssessment(
        investigation_id=payload.investigation_id,
        complaint_id=payload.complaint_id,
        indicator_id=payload.indicator_id,
        risk_category=result.risk_category,
        risk_level=result.risk_level,
        supporting_indicators_json=supporting,
        evidence_references_json=ev_refs,
        triggered_rules_json=result.triggered_rules,
        explanation=result.explanation,
        confidence_limitations=result.confidence_limitations,
        verification_status="unverified_assessment",
        assessed_by=actor,
    )
    db.add(ra)
    await db.flush()

    db.add(
        AuditEvent(
            action="risk_assessment.created",
            resource_type="risk_assessment",
            resource_id=str(ra.id),
            outcome="success",
            details=f"Assessment level '{ra.risk_level}' for category '{ra.risk_category}'.",
        )
    )
    await db.commit()
    return _to_risk_resp(ra)


@router.get(
    "/risk-assessments",
    response_model=RiskAssessmentListResponse,
    tags=["Risk Assessments"],
)
async def list_risk_assessments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
) -> RiskAssessmentListResponse:
    total = (
        await db.execute(select(func.count()).select_from(ExplainableRiskAssessment))
    ).scalar_one()
    rows = (
        await db.execute(
            select(ExplainableRiskAssessment)
            .order_by(ExplainableRiskAssessment.assessed_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return RiskAssessmentListResponse(
        items=[_to_risk_resp(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/risk-assessments/{assessment_id}",
    response_model=RiskAssessmentResponse,
    tags=["Risk Assessments"],
)
async def get_risk_assessment(
    assessment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> RiskAssessmentResponse:
    ra = (
        await db.execute(
            select(ExplainableRiskAssessment).where(
                ExplainableRiskAssessment.id == assessment_id
            )
        )
    ).scalars().first()
    if ra is None:
        raise HTTPException(status_code=404, detail="Risk assessment not found.")
    return _to_risk_resp(ra)


# --- Phase 2 Dashboard Stats ---
@router.get(
    "/dashboard/phase2",
    response_model=Phase2DashboardStats,
    tags=["Dashboard"],
)
async def get_phase2_dashboard_stats(
    db: AsyncSession = Depends(get_db_session),
) -> Phase2DashboardStats:
    settings = get_settings()
    total_insp = (
        await db.execute(select(func.count()).select_from(WebsiteInspection))
    ).scalar_one()
    blocked_insp = (
        await db.execute(
            select(func.count())
            .select_from(WebsiteInspection)
            .where(WebsiteInspection.status == "blocked_unsafe")
        )
    ).scalar_one()

    pay_rows = (
        await db.execute(
            select(Indicator.id).where(
                Indicator.indicator_type.in_(PAYMENT_INDICATOR_TYPES)
            )
        )
    ).scalars().all()
    pay_counts = await get_shared_complaint_counts(db, list(pay_rows))
    shared_pay = sum(1 for c in pay_counts.values() if c > 1)

    total_ev = (
        await db.execute(select(func.count()).select_from(EvidenceRecord))
    ).scalar_one()
    total_ra = (
        await db.execute(select(func.count()).select_from(ExplainableRiskAssessment))
    ).scalar_one()

    level_rows = (
        await db.execute(
            select(
                ExplainableRiskAssessment.risk_level, func.count()
            ).group_by(ExplainableRiskAssessment.risk_level)
        )
    ).all()
    risk_breakdown = {str(r[0]): int(r[1]) for r in level_rows}

    return Phase2DashboardStats(
        website_inspection_enabled=settings.website_inspection_enabled,
        total_website_inspections=total_insp,
        blocked_unsafe_inspections=blocked_insp,
        total_payment_indicators=len(pay_rows),
        shared_payment_indicators=shared_pay,
        total_evidence_records=total_ev,
        total_risk_assessments=total_ra,
        risk_levels_breakdown=risk_breakdown,
        timestamp=datetime.now(timezone.utc),
    )
