"""Phase 1 API endpoints: NCRP Complaints, Indicators, Investigations, and Intelligence Dashboard."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import require_roles
from app.database.session import get_db_session
from app.intelligence.agent_bridge import analyze_investigation_with_agents
from app.intelligence.file_parser import (
    REQUIRED_CANONICAL_FIELDS,
    parse_tabular_bytes,
    read_stored_file,
    store_uploaded_file,
    suggest_column_mapping,
    validate_email_syntax,
    validate_phone_syntax,
)
from app.intelligence.processor import (
    get_shared_complaint_counts,
    process_complaint_indicators,
)
from app.models.audit import AuditEvent
from app.models.investigation import (
    Complaint,
    ComplaintImport,
    ComplaintIndicator,
    Indicator,
    Investigation,
)
from app.schemas.phase1 import (
    AuditEventBrief,
    ComplaintDetailResponse,
    ComplaintIntelligenceStats,
    ComplaintListResponse,
    ComplaintSummary,
    ImportConfirmRequest,
    ImportPreviewResponse,
    ImportPreviewRow,
    ImportSummaryResponse,
    IndicatorListResponse,
    IndicatorSummary,
    InvestigationCreateRequest,
    InvestigationDetailResponse,
    InvestigationListResponse,
    InvestigationNoteRequest,
    InvestigationSummary,
    LinkedInvestigationBrief,
    RelatedComplaintItem,
    RelatedComplaintsResponse,
)

router = APIRouter()

MUTATION_ROLES = ("admin", "lead_investigator", "analyst")


def _parse_amount(raw: str | None) -> float | None:
    if not raw:
        return None
    cleaned = raw.replace(",", "").replace("₹", "").replace("$", "").strip()
    try:
        return float(Decimal(cleaned))
    except (InvalidOperation, ValueError):
        return None


def _parse_timestamp(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _to_import_summary(imp: ComplaintImport) -> ImportSummaryResponse:
    return ImportSummaryResponse(
        import_id=imp.id,
        original_filename=imp.original_filename,
        file_extension=imp.file_extension,
        file_size_bytes=imp.file_size_bytes,
        file_sha256=imp.file_sha256,
        status=imp.status,
        total_rows=imp.total_rows,
        imported_rows=imp.imported_rows,
        duplicate_rows=imp.duplicate_rows,
        skipped_rows=imp.skipped_rows,
        indicators_extracted=imp.indicators_extracted,
        validation_warnings=imp.validation_warnings or [],
        imported_by=imp.imported_by,
        created_at=imp.created_at,
        completed_at=imp.completed_at,
    )


def _actor_label(claims: dict) -> str:
    return str(claims.get("email") or claims.get("sub") or "authenticated_user")


# --- Complaints Import ---
@router.post(
    "/complaints/import/preview",
    response_model=ImportPreviewResponse,
    tags=["Complaints"],
)
async def preview_complaint_import(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> ImportPreviewResponse:
    """Validate and preview an uploaded CSV or XLSX complaint file before import."""
    content = await file.read()
    try:
        stored = store_uploaded_file(file.filename or "upload", content)
        headers, rows = parse_tabular_bytes(content, stored.file_extension)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    mapping = suggest_column_mapping(headers)
    missing = [f for f in REQUIRED_CANONICAL_FIELDS if f not in mapping]

    # Collect existing reference numbers to detect duplicates
    existing_refs = set(
        (await db.execute(select(Complaint.reference_number))).scalars().all()
    )
    seen_in_file: set[str] = set()
    ref_col = mapping.get("reference_number")
    email_col = mapping.get("contact_email")
    phone_col = mapping.get("contact_phone")

    warnings: list[str] = []
    if missing:
        warnings.append(f"Missing required column mappings: {', '.join(missing)}.")

    duplicate_count = 0
    preview_rows: list[ImportPreviewRow] = []
    for idx, row in enumerate(rows, start=1):
        row_warnings: list[str] = []
        is_dup = False
        if ref_col:
            ref_val = row.get(ref_col, "").strip()
            if not ref_val:
                row_warnings.append("Missing reference_number.")
            elif ref_val in existing_refs or ref_val in seen_in_file:
                is_dup = True
                duplicate_count += 1
                row_warnings.append(f"Duplicate reference '{ref_val}'.")
            else:
                seen_in_file.add(ref_val)
        if email_col and row.get(email_col):
            if not validate_email_syntax(row[email_col]):
                row_warnings.append("Invalid email syntax.")
        if phone_col and row.get(phone_col):
            if not validate_phone_syntax(row[phone_col]):
                row_warnings.append("Invalid phone syntax.")

        if idx <= 25:
            preview_rows.append(
                ImportPreviewRow(
                    row_number=idx,
                    data=row,
                    warnings=row_warnings,
                    is_duplicate=is_dup,
                )
            )
        warnings.extend(f"Row {idx}: {w}" for w in row_warnings)

    imp = ComplaintImport(
        original_filename=stored.original_filename,
        stored_filename=stored.stored_filename,
        file_extension=stored.file_extension,
        file_size_bytes=stored.file_size_bytes,
        file_sha256=stored.file_sha256,
        status="previewed",
        detected_columns=headers,
        column_mapping=mapping,
        validation_warnings=warnings[:100],
        total_rows=len(rows),
        duplicate_rows=duplicate_count,
        imported_by=_actor_label(claims),
    )
    db.add(imp)
    await db.flush()

    db.add(
        AuditEvent(
            action="complaint_import.previewed",
            resource_type="complaint_import",
            resource_id=str(imp.id),
            outcome="success",
            details=f"Previewed {len(rows)} rows from '{stored.original_filename}' (sha256: {stored.file_sha256[:12]}...).",
            metadata_json={"imported_by": _actor_label(claims), "duplicates": duplicate_count},
        )
    )
    await db.commit()

    return ImportPreviewResponse(
        import_id=imp.id,
        original_filename=imp.original_filename,
        file_extension=imp.file_extension,
        file_size_bytes=imp.file_size_bytes,
        file_sha256=imp.file_sha256,
        detected_columns=headers,
        suggested_mapping=mapping,
        required_fields=list(REQUIRED_CANONICAL_FIELDS),
        missing_required_fields=missing,
        total_rows=len(rows),
        duplicate_rows=duplicate_count,
        warning_count=len(warnings),
        validation_warnings=warnings[:100],
        preview_rows=preview_rows,
    )


@router.post(
    "/complaints/import/confirm",
    response_model=ImportSummaryResponse,
    tags=["Complaints"],
)
async def confirm_complaint_import(
    payload: ImportConfirmRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> ImportSummaryResponse:
    """Confirm a previewed import, persist complaints, and run indicator extraction."""
    imp = (
        await db.execute(
            select(ComplaintImport).where(ComplaintImport.id == payload.import_id)
        )
    ).scalars().first()
    if imp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint import record not found.",
        )
    if imp.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This import has already been confirmed.",
        )

    mapping = {**(imp.column_mapping or {}), **payload.column_mapping}
    missing = [f for f in REQUIRED_CANONICAL_FIELDS if not mapping.get(f)]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Required column mappings missing: {', '.join(missing)}.",
        )

    content = read_stored_file(imp.stored_filename)
    _, rows = parse_tabular_bytes(content, imp.file_extension)

    existing_refs = set(
        (await db.execute(select(Complaint.reference_number))).scalars().all()
    )
    imported_count = 0
    duplicate_count = 0
    skipped_count = 0
    total_indicators = 0
    warnings: list[str] = []

    for idx, row in enumerate(rows, start=1):
        ref_val = row.get(mapping["reference_number"], "").strip()
        cat_val = row.get(mapping["category"], "").strip()
        sum_val = row.get(mapping["summary"], "").strip()

        if not ref_val or not cat_val or not sum_val:
            skipped_count += 1
            warnings.append(f"Row {idx}: skipped due to missing required field.")
            continue

        if ref_val in existing_refs:
            duplicate_count += 1
            if payload.skip_duplicates:
                continue
            ref_val = f"{ref_val}-DUP-{idx}"

        existing_refs.add(ref_val)
        phone_val = row.get(mapping.get("contact_phone", ""), "").strip() or None
        email_val = row.get(mapping.get("contact_email", ""), "").strip() or None

        complaint = Complaint(
            reference_number=ref_val,
            source=row.get(mapping.get("source", ""), "").strip() or "NCRP",
            category=cat_val,
            summary=sum_val,
            status=row.get(mapping.get("status", ""), "").strip() or "intake",
            reported_loss_amount=_parse_amount(
                row.get(mapping.get("reported_loss_amount", ""), "")
            ),
            currency=row.get(mapping.get("currency", ""), "").strip() or "INR",
            incident_timestamp=_parse_timestamp(
                row.get(mapping.get("incident_timestamp", ""), "")
            ),
            contact_phone=phone_val,
            contact_email=email_val,
            source_row_number=idx,
            extraction_status="processing",
            raw_record_json=row,
            import_id=imp.id,
        )
        db.add(complaint)
        await db.flush()

        # Run deterministic indicator extraction across mapped + raw fields
        extraction_fields = {
            "summary": sum_val,
            "contact_phone": phone_val or "",
            "contact_email": email_val or "",
        }
        for k, v in row.items():
            if k not in mapping.values():
                extraction_fields[k] = v

        total_indicators += await process_complaint_indicators(
            db, complaint, extraction_fields
        )
        imported_count += 1

    imp.column_mapping = mapping
    imp.imported_rows = imported_count
    imp.duplicate_rows = duplicate_count
    imp.skipped_rows = skipped_count
    imp.indicators_extracted = total_indicators
    imp.validation_warnings = (imp.validation_warnings or []) + warnings[:50]
    imp.status = "completed"
    imp.completed_at = datetime.now(timezone.utc)

    db.add(
        AuditEvent(
            action="complaint_import.completed",
            resource_type="complaint_import",
            resource_id=str(imp.id),
            outcome="success",
            details=(
                f"Imported {imported_count} complaints, skipped {skipped_count}, "
                f"duplicates {duplicate_count}, extracted {total_indicators} indicator links."
            ),
            metadata_json={"imported_by": _actor_label(claims)},
        )
    )
    await db.commit()
    return _to_import_summary(imp)


@router.get(
    "/complaints/imports",
    response_model=list[ImportSummaryResponse],
    tags=["Complaints"],
)
async def list_complaint_imports(
    db: AsyncSession = Depends(get_db_session),
) -> list[ImportSummaryResponse]:
    """Return complaint import history ordered by most recent."""
    rows = (
        await db.execute(
            select(ComplaintImport).order_by(ComplaintImport.created_at.desc()).limit(50)
        )
    ).scalars().all()
    return [_to_import_summary(imp) for imp in rows]


@router.get("/complaints", response_model=ComplaintListResponse, tags=["Complaints"])
async def list_complaints(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    category: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db_session),
) -> ComplaintListResponse:
    """List complaints with pagination, search, and category/status filters."""
    stmt = select(Complaint)
    count_stmt = select(func.count()).select_from(Complaint)

    if search:
        term = f"%{search.strip()}%"
        cond = or_(
            Complaint.reference_number.ilike(term),
            Complaint.summary.ilike(term),
            Complaint.category.ilike(term),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if category:
        stmt = stmt.where(Complaint.category == category)
        count_stmt = count_stmt.where(Complaint.category == category)
    if status_filter:
        stmt = stmt.where(Complaint.status == status_filter)
        count_stmt = count_stmt.where(Complaint.status == status_filter)

    total = (await db.execute(count_stmt)).scalar_one()
    rows = (
        await db.execute(
            stmt.order_by(Complaint.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    comp_ids = [c.id for c in rows]
    ind_counts: dict[uuid.UUID, int] = {}
    if comp_ids:
        cnt_rows = (
            await db.execute(
                select(
                    ComplaintIndicator.complaint_id,
                    func.count(func.distinct(ComplaintIndicator.indicator_id)),
                )
                .where(ComplaintIndicator.complaint_id.in_(comp_ids))
                .group_by(ComplaintIndicator.complaint_id)
            )
        ).all()
        ind_counts = {r[0]: int(r[1]) for r in cnt_rows}

    items = [
        ComplaintSummary(
            id=c.id,
            reference_number=c.reference_number,
            source=c.source,
            category=c.category,
            summary=c.summary,
            status=c.status,
            reported_loss_amount=float(c.reported_loss_amount)
            if c.reported_loss_amount is not None
            else None,
            currency=c.currency,
            contact_phone=c.contact_phone,
            contact_email=c.contact_email,
            extraction_status=c.extraction_status,
            indicator_count=ind_counts.get(c.id, 0),
            created_at=c.created_at,
        )
        for c in rows
    ]
    return ComplaintListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/complaints/{complaint_id}",
    response_model=ComplaintDetailResponse,
    tags=["Complaints"],
)
async def get_complaint_detail(
    complaint_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> ComplaintDetailResponse:
    """Return full complaint details, original raw record, investigations, and audit history."""
    complaint = (
        await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    ).scalars().first()
    if complaint is None:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    source_filename: str | None = None
    if complaint.import_id:
        imp = (
            await db.execute(
                select(ComplaintImport).where(ComplaintImport.id == complaint.import_id)
            )
        ).scalars().first()
        source_filename = imp.original_filename if imp else None

    invs = (
        await db.execute(
            select(Investigation).where(Investigation.complaint_id == complaint.id)
        )
    ).scalars().all()
    audits = (
        await db.execute(
            select(AuditEvent)
            .where(
                or_(
                    AuditEvent.resource_id == str(complaint.id),
                    AuditEvent.resource_id == str(complaint.import_id)
                    if complaint.import_id
                    else False,
                )
            )
            .order_by(AuditEvent.occurred_at.desc())
            .limit(20)
        )
    ).scalars().all()

    return ComplaintDetailResponse(
        id=complaint.id,
        reference_number=complaint.reference_number,
        source=complaint.source,
        category=complaint.category,
        summary=complaint.summary,
        status=complaint.status,
        reported_loss_amount=float(complaint.reported_loss_amount)
        if complaint.reported_loss_amount is not None
        else None,
        currency=complaint.currency,
        incident_timestamp=complaint.incident_timestamp,
        contact_phone=complaint.contact_phone,
        contact_email=complaint.contact_email,
        source_row_number=complaint.source_row_number,
        extraction_status=complaint.extraction_status,
        raw_record_json=complaint.raw_record_json or {},
        source_import_id=complaint.import_id,
        source_filename=source_filename,
        linked_investigations=[
            LinkedInvestigationBrief(
                id=i.id,
                case_number=i.case_number,
                title=i.title,
                status=i.status,
                priority=i.priority,
            )
            for i in invs
        ],
        processing_history=[
            AuditEventBrief(
                id=a.id,
                action=a.action,
                outcome=a.outcome,
                details=a.details,
                occurred_at=a.occurred_at,
            )
            for a in audits
        ],
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
    )


@router.get(
    "/complaints/{complaint_id}/indicators",
    response_model=list[IndicatorSummary],
    tags=["Complaints"],
)
async def get_complaint_indicators(
    complaint_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> list[IndicatorSummary]:
    """Return all indicators extracted from a specific complaint with shared counts."""
    complaint = (
        await db.execute(select(Complaint).where(Complaint.id == complaint_id))
    ).scalars().first()
    if complaint is None:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    links = (
        await db.execute(
            select(ComplaintIndicator, Indicator)
            .join(Indicator, ComplaintIndicator.indicator_id == Indicator.id)
            .where(ComplaintIndicator.complaint_id == complaint.id)
        )
    ).all()
    ind_ids = list({ind.id for _, ind in links})
    shared_counts = await get_shared_complaint_counts(db, ind_ids)

    return [
        IndicatorSummary(
            id=ind.id,
            indicator_type=ind.indicator_type,
            original_value=link.original_value or ind.original_value or ind.value,
            normalized_value=ind.normalized_value or ind.value,
            validation_status=ind.validation_status,
            verification_status=ind.verification_status,
            extraction_method=link.extraction_method or ind.extraction_method,
            confidence_score=ind.confidence_score,
            related_complaint_count=shared_counts.get(ind.id, 1),
            source_field=link.source_field,
            evidence_excerpt=link.evidence_excerpt,
            extracted_at=link.extracted_at,
        )
        for link, ind in links
    ]


# --- Indicators ---
@router.get("/indicators", response_model=IndicatorListResponse, tags=["Indicators"])
async def list_indicators(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    indicator_type: str | None = Query(None),
    search: str | None = Query(None),
    shared_only: bool = Query(False),
    db: AsyncSession = Depends(get_db_session),
) -> IndicatorListResponse:
    """List extracted indicators with type filtering, search, and related complaint counts."""
    stmt = select(Indicator)
    if indicator_type:
        stmt = stmt.where(Indicator.indicator_type == indicator_type)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Indicator.normalized_value.ilike(term),
                Indicator.original_value.ilike(term),
                Indicator.value.ilike(term),
            )
        )

    rows = (
        await db.execute(stmt.order_by(Indicator.extracted_at.desc()))
    ).scalars().all()
    ind_ids = [i.id for i in rows]
    shared_counts = await get_shared_complaint_counts(db, ind_ids)

    if shared_only:
        rows = [r for r in rows if shared_counts.get(r.id, 0) > 1]

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]

    items = [
        IndicatorSummary(
            id=ind.id,
            indicator_type=ind.indicator_type,
            original_value=ind.original_value or ind.value,
            normalized_value=ind.normalized_value or ind.value,
            validation_status=ind.validation_status,
            verification_status=ind.verification_status,
            extraction_method=ind.extraction_method,
            confidence_score=ind.confidence_score,
            related_complaint_count=shared_counts.get(ind.id, 0),
            extracted_at=ind.extracted_at,
        )
        for ind in page_rows
    ]
    return IndicatorListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/indicators/{indicator_id}",
    response_model=IndicatorSummary,
    tags=["Indicators"],
)
async def get_indicator_detail(
    indicator_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> IndicatorSummary:
    """Return details for a single extracted indicator."""
    ind = (
        await db.execute(select(Indicator).where(Indicator.id == indicator_id))
    ).scalars().first()
    if ind is None:
        raise HTTPException(status_code=404, detail="Indicator not found.")
    counts = await get_shared_complaint_counts(db, [ind.id])
    return IndicatorSummary(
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
    )


@router.get(
    "/indicators/{indicator_id}/related-complaints",
    response_model=RelatedComplaintsResponse,
    tags=["Indicators"],
)
async def get_indicator_related_complaints(
    indicator_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> RelatedComplaintsResponse:
    """Return all complaints linked to an indicator via deterministic extraction."""
    ind_summary = await get_indicator_detail(indicator_id, db)
    rows = (
        await db.execute(
            select(ComplaintIndicator, Complaint)
            .join(Complaint, ComplaintIndicator.complaint_id == Complaint.id)
            .where(ComplaintIndicator.indicator_id == indicator_id)
            .order_by(Complaint.created_at.desc())
        )
    ).all()

    related = [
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
    ]
    return RelatedComplaintsResponse(
        indicator=ind_summary,
        related_complaints=related,
    )


# --- Investigations ---
@router.post(
    "/investigations",
    response_model=InvestigationSummary,
    status_code=status.HTTP_201_CREATED,
    tags=["Investigations"],
)
async def create_investigation(
    payload: InvestigationCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> InvestigationSummary:
    """Create a formal investigation case optionally linked to a complaint."""
    complaint_ref: str | None = None
    if payload.complaint_id:
        complaint = (
            await db.execute(
                select(Complaint).where(Complaint.id == payload.complaint_id)
            )
        ).scalars().first()
        if complaint is None:
            raise HTTPException(status_code=404, detail="Linked complaint not found.")
        complaint_ref = complaint.reference_number

    actor = _actor_label(claims)
    now_iso = datetime.now(timezone.utc).isoformat()
    case_number = f"CASE-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

    inv = Investigation(
        case_number=case_number,
        title=payload.title.strip(),
        description=payload.description,
        priority=payload.priority,
        status="open",
        complaint_id=payload.complaint_id,
        notes_json=[],
        activity_log_json=[
            {
                "timestamp": now_iso,
                "actor": actor,
                "action": "investigation.created",
                "detail": f"Created case {case_number}.",
            }
        ],
    )
    db.add(inv)
    await db.flush()

    db.add(
        AuditEvent(
            action="investigation.created",
            resource_type="investigation",
            resource_id=str(inv.id),
            outcome="success",
            details=f"Case {case_number} created by {actor}.",
        )
    )
    await db.commit()

    return InvestigationSummary(
        id=inv.id,
        case_number=inv.case_number,
        title=inv.title,
        status=inv.status,
        priority=inv.priority,
        complaint_id=inv.complaint_id,
        complaint_reference=complaint_ref,
        note_count=0,
        created_at=inv.created_at,
        updated_at=inv.updated_at,
    )


@router.get(
    "/investigations",
    response_model=InvestigationListResponse,
    tags=["Investigations"],
)
async def list_investigations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
) -> InvestigationListResponse:
    """List investigations with pagination."""
    total = (
        await db.execute(select(func.count()).select_from(Investigation))
    ).scalar_one()
    rows = (
        await db.execute(
            select(Investigation)
            .order_by(Investigation.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    comp_ids = [i.complaint_id for i in rows if i.complaint_id]
    comp_map: dict[uuid.UUID, str] = {}
    if comp_ids:
        comps = (
            await db.execute(select(Complaint).where(Complaint.id.in_(comp_ids)))
        ).scalars().all()
        comp_map = {c.id: c.reference_number for c in comps}

    items = [
        InvestigationSummary(
            id=i.id,
            case_number=i.case_number,
            title=i.title,
            status=i.status,
            priority=i.priority,
            complaint_id=i.complaint_id,
            complaint_reference=comp_map.get(i.complaint_id) if i.complaint_id else None,
            note_count=len(i.notes_json or []),
            created_at=i.created_at,
            updated_at=i.updated_at,
        )
        for i in rows
    ]
    return InvestigationListResponse(
        items=items, total=total, page=page, page_size=page_size
    )


@router.get(
    "/investigations/{investigation_id}",
    response_model=InvestigationDetailResponse,
    tags=["Investigations"],
)
async def get_investigation_detail(
    investigation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> InvestigationDetailResponse:
    """Return full Investigation Room payload with complaint, indicators, and related cases."""
    inv = (
        await db.execute(
            select(Investigation).where(Investigation.id == investigation_id)
        )
    ).scalars().first()
    if inv is None:
        raise HTTPException(status_code=404, detail="Investigation not found.")

    complaint_summary: ComplaintSummary | None = None
    indicators: list[IndicatorSummary] = []
    related_complaints: list[RelatedComplaintItem] = []

    if inv.complaint_id:
        complaint = (
            await db.execute(
                select(Complaint).where(Complaint.id == inv.complaint_id)
            )
        ).scalars().first()
        if complaint is not None:
            indicators = await get_complaint_indicators(complaint.id, db)
            complaint_summary = ComplaintSummary(
                id=complaint.id,
                reference_number=complaint.reference_number,
                source=complaint.source,
                category=complaint.category,
                summary=complaint.summary,
                status=complaint.status,
                reported_loss_amount=float(complaint.reported_loss_amount)
                if complaint.reported_loss_amount is not None
                else None,
                currency=complaint.currency,
                contact_phone=complaint.contact_phone,
                contact_email=complaint.contact_email,
                extraction_status=complaint.extraction_status,
                indicator_count=len(indicators),
                created_at=complaint.created_at,
            )

            ind_ids = list({i.id for i in indicators})
            if ind_ids:
                rel_rows = (
                    await db.execute(
                        select(ComplaintIndicator, Complaint)
                        .join(
                            Complaint, ComplaintIndicator.complaint_id == Complaint.id
                        )
                        .where(
                            ComplaintIndicator.indicator_id.in_(ind_ids),
                            ComplaintIndicator.complaint_id != complaint.id,
                        )
                    )
                ).all()
                seen_rel: set[tuple[uuid.UUID, str]] = set()
                for link, rc in rel_rows:
                    key = (rc.id, link.original_value)
                    if key in seen_rel:
                        continue
                    seen_rel.add(key)
                    related_complaints.append(
                        RelatedComplaintItem(
                            complaint_id=rc.id,
                            reference_number=rc.reference_number,
                            category=rc.category,
                            status=rc.status,
                            source_field=link.source_field,
                            original_value=link.original_value,
                            evidence_excerpt=link.evidence_excerpt,
                            created_at=rc.created_at,
                        )
                    )

    return InvestigationDetailResponse(
        id=inv.id,
        case_number=inv.case_number,
        title=inv.title,
        description=inv.description,
        status=inv.status,
        priority=inv.priority,
        complaint=complaint_summary,
        indicators=indicators,
        related_complaints=related_complaints,
        notes=inv.notes_json or [],
        activity_history=inv.activity_log_json or [],
        created_at=inv.created_at,
        updated_at=inv.updated_at,
    )


@router.post(
    "/investigations/{investigation_id}/notes",
    response_model=InvestigationDetailResponse,
    tags=["Investigations"],
)
async def add_investigation_note(
    investigation_id: uuid.UUID,
    payload: InvestigationNoteRequest,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> InvestigationDetailResponse:
    """Append an investigator note and record an activity log entry."""
    inv = (
        await db.execute(
            select(Investigation).where(Investigation.id == investigation_id)
        )
    ).scalars().first()
    if inv is None:
        raise HTTPException(status_code=404, detail="Investigation not found.")

    actor = _actor_label(claims)
    now_iso = datetime.now(timezone.utc).isoformat()
    notes = list(inv.notes_json or [])
    notes.append(
        {
            "id": str(uuid.uuid4()),
            "author": actor,
            "content": payload.content.strip(),
            "created_at": now_iso,
        }
    )
    activity = list(inv.activity_log_json or [])
    activity.append(
        {
            "timestamp": now_iso,
            "actor": actor,
            "action": "note.added",
            "detail": "Added investigator note.",
        }
    )
    inv.notes_json = notes
    inv.activity_log_json = activity
    await db.commit()
    return await get_investigation_detail(investigation_id, db)


@router.post(
    "/investigations/{investigation_id}/analyze",
    tags=["Investigations"],
)
async def analyze_investigation(
    investigation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
    claims: dict = Depends(require_roles(*MUTATION_ROLES)),
) -> dict:
    """Run the 6-agent architecture over real complaint facts with epistemic separation."""
    detail = await get_investigation_detail(investigation_id, db)
    ind_dicts = [i.model_dump(mode="json") for i in detail.indicators]
    shared_dicts = [i for i in ind_dicts if i.get("related_complaint_count", 0) > 1]
    summary = detail.complaint.summary if detail.complaint else (detail.description or detail.title)
    result = await analyze_investigation_with_agents(
        investigation_id=str(detail.id),
        complaint_summary=summary,
        extracted_indicators=ind_dicts,
        shared_indicators=shared_dicts,
    )
    db.add(
        AuditEvent(
            action="investigation.agent_analysis",
            resource_type="investigation",
            resource_id=str(detail.id),
            outcome="success",
            details=f"6-agent analysis invoked by {_actor_label(claims)}.",
        )
    )
    await db.commit()
    return result


# --- Dashboard Complaint Intelligence ---
@router.get(
    "/dashboard/complaint-intelligence",
    response_model=ComplaintIntelligenceStats,
    tags=["Dashboard"],
)
async def get_complaint_intelligence_dashboard(
    db: AsyncSession = Depends(get_db_session),
) -> ComplaintIntelligenceStats:
    """Return real database counts and distributions for complaint intelligence."""
    total_complaints = (
        await db.execute(select(func.count()).select_from(Complaint))
    ).scalar_one()
    total_imports = (
        await db.execute(select(func.count()).select_from(ComplaintImport))
    ).scalar_one()
    total_indicators = (
        await db.execute(select(func.count()).select_from(Indicator))
    ).scalar_one()
    total_investigations = (
        await db.execute(select(func.count()).select_from(Investigation))
    ).scalar_one()

    type_rows = (
        await db.execute(
            select(Indicator.indicator_type, func.count()).group_by(
                Indicator.indicator_type
            )
        )
    ).all()
    indicators_by_type = {str(r[0]): int(r[1]) for r in type_rows}

    cat_rows = (
        await db.execute(
            select(Complaint.category, func.count()).group_by(Complaint.category)
        )
    ).all()
    complaints_by_category = {str(r[0]): int(r[1]) for r in cat_rows}

    shared_sub = (
        select(ComplaintIndicator.indicator_id)
        .group_by(ComplaintIndicator.indicator_id)
        .having(func.count(func.distinct(ComplaintIndicator.complaint_id)) > 1)
        .subquery()
    )
    shared_count = (
        await db.execute(select(func.count()).select_from(shared_sub))
    ).scalar_one()

    recent_imports = (
        await db.execute(
            select(ComplaintImport)
            .order_by(ComplaintImport.created_at.desc())
            .limit(5)
        )
    ).scalars().all()

    return ComplaintIntelligenceStats(
        total_complaints=total_complaints,
        total_imports=total_imports,
        total_indicators=total_indicators,
        shared_indicators_count=shared_count,
        total_investigations=total_investigations,
        indicators_by_type=indicators_by_type,
        complaints_by_category=complaints_by_category,
        recent_imports=[_to_import_summary(i) for i in recent_imports],
        timestamp=datetime.now(timezone.utc),
    )
