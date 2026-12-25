"""Pydantic request and response schemas for Phase 1 Complaint Intelligence Engine."""

from datetime import datetime
from typing import Any
import uuid

from pydantic import BaseModel, Field


# --- Auth ---
class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="analyst", pattern="^(analyst|lead_investigator|viewer)$")


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    email: str
    full_name: str


# --- Imports ---
class ImportPreviewRow(BaseModel):
    row_number: int
    data: dict[str, str]
    warnings: list[str] = Field(default_factory=list)
    is_duplicate: bool = False


class ImportPreviewResponse(BaseModel):
    import_id: uuid.UUID
    original_filename: str
    file_extension: str
    file_size_bytes: int
    file_sha256: str
    detected_columns: list[str]
    suggested_mapping: dict[str, str]
    required_fields: list[str]
    missing_required_fields: list[str]
    total_rows: int
    duplicate_rows: int
    warning_count: int
    validation_warnings: list[str]
    preview_rows: list[ImportPreviewRow]


class ImportConfirmRequest(BaseModel):
    import_id: uuid.UUID
    column_mapping: dict[str, str] = Field(default_factory=dict)
    skip_duplicates: bool = True


class ImportSummaryResponse(BaseModel):
    import_id: uuid.UUID
    original_filename: str
    file_extension: str
    file_size_bytes: int
    file_sha256: str
    status: str
    total_rows: int
    imported_rows: int
    duplicate_rows: int
    skipped_rows: int
    indicators_extracted: int
    validation_warnings: list[str]
    imported_by: str
    created_at: datetime
    completed_at: datetime | None = None


# --- Complaints ---
class ComplaintSummary(BaseModel):
    id: uuid.UUID
    reference_number: str
    source: str
    category: str
    summary: str
    status: str
    reported_loss_amount: float | None = None
    currency: str
    contact_phone: str | None = None
    contact_email: str | None = None
    extraction_status: str
    indicator_count: int = 0
    created_at: datetime


class ComplaintListResponse(BaseModel):
    items: list[ComplaintSummary]
    total: int
    page: int
    page_size: int


class LinkedInvestigationBrief(BaseModel):
    id: uuid.UUID
    case_number: str
    title: str
    status: str
    priority: str


class AuditEventBrief(BaseModel):
    id: uuid.UUID
    action: str
    outcome: str
    details: str | None = None
    occurred_at: datetime


class ComplaintDetailResponse(BaseModel):
    id: uuid.UUID
    reference_number: str
    source: str
    category: str
    summary: str
    status: str
    reported_loss_amount: float | None = None
    currency: str
    incident_timestamp: datetime | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    source_row_number: int | None = None
    extraction_status: str
    raw_record_json: dict[str, Any]
    source_import_id: uuid.UUID | None = None
    source_filename: str | None = None
    linked_investigations: list[LinkedInvestigationBrief] = Field(default_factory=list)
    processing_history: list[AuditEventBrief] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# --- Indicators ---
class IndicatorSummary(BaseModel):
    id: uuid.UUID
    indicator_type: str
    original_value: str
    normalized_value: str
    validation_status: str
    verification_status: str
    extraction_method: str
    confidence_score: int
    related_complaint_count: int = 0
    source_field: str | None = None
    evidence_excerpt: str | None = None
    extracted_at: datetime


class IndicatorListResponse(BaseModel):
    items: list[IndicatorSummary]
    total: int
    page: int
    page_size: int


class RelatedComplaintItem(BaseModel):
    complaint_id: uuid.UUID
    reference_number: str
    category: str
    status: str
    source_field: str
    original_value: str
    evidence_excerpt: str | None = None
    created_at: datetime


class RelatedComplaintsResponse(BaseModel):
    indicator: IndicatorSummary
    related_complaints: list[RelatedComplaintItem]
    disclaimer: str = (
        "A shared indicator does not automatically imply common ownership, "
        "attribution, or criminal activity."
    )


# --- Investigations ---
class InvestigationCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: str | None = None
    priority: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    complaint_id: uuid.UUID | None = None


class InvestigationNoteRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)


class InvestigationSummary(BaseModel):
    id: uuid.UUID
    case_number: str
    title: str
    status: str
    priority: str
    complaint_id: uuid.UUID | None = None
    complaint_reference: str | None = None
    note_count: int = 0
    created_at: datetime
    updated_at: datetime


class InvestigationListResponse(BaseModel):
    items: list[InvestigationSummary]
    total: int
    page: int
    page_size: int


class InvestigationDetailResponse(BaseModel):
    id: uuid.UUID
    case_number: str
    title: str
    description: str | None = None
    status: str
    priority: str
    complaint: ComplaintSummary | None = None
    indicators: list[IndicatorSummary] = Field(default_factory=list)
    related_complaints: list[RelatedComplaintItem] = Field(default_factory=list)
    notes: list[dict[str, Any]] = Field(default_factory=list)
    activity_history: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# --- Dashboard ---
class ComplaintIntelligenceStats(BaseModel):
    source: str = "real"
    total_complaints: int
    total_imports: int
    total_indicators: int
    shared_indicators_count: int
    total_investigations: int
    indicators_by_type: dict[str, int]
    complaints_by_category: dict[str, int]
    recent_imports: list[ImportSummaryResponse]
    disclaimer: str = (
        "All statistics are queried directly from the primary database. "
        "Extracted indicators are unverified leads until human review."
    )
    timestamp: datetime
