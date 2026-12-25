"""Pydantic schemas for Phase 2: Website, Payment, Evidence Vault, and Risk Assessment APIs."""

from datetime import datetime
from typing import Any
import uuid

from pydantic import BaseModel, Field


# --- Website Intelligence ---
class WebsiteInspectRequest(BaseModel):
    url: str = Field(..., min_length=3, max_length=1024)
    indicator_id: uuid.UUID | None = None
    investigation_id: uuid.UUID | None = None


class WebsiteInspectionResponse(BaseModel):
    id: uuid.UUID
    indicator_id: uuid.UUID | None = None
    investigation_id: uuid.UUID | None = None
    submitted_url: str
    normalized_url: str | None = None
    hostname: str | None = None
    scheme: str | None = None
    status: str
    http_status_code: int | None = None
    final_url: str | None = None
    redirect_chain: list[dict[str, Any]] = Field(default_factory=list)
    response_headers: dict[str, str] = Field(default_factory=dict)
    response_size_bytes: int | None = None
    page_title: str | None = None
    observable_characteristics: dict[str, Any] = Field(default_factory=dict)
    suspicious_patterns: list[dict[str, Any]] = Field(default_factory=list)
    verification_status: str
    error_detail: str | None = None
    requested_by: str
    inspected_at: datetime


class WebsiteHistoryResponse(BaseModel):
    items: list[WebsiteInspectionResponse]
    total: int
    page: int
    page_size: int
    live_inspection_enabled: bool


# --- Evidence Vault ---
class EvidenceRecordResponse(BaseModel):
    id: uuid.UUID
    title: str
    evidence_type: str
    source_reference: str
    collection_method: str
    sha256_hash: str
    original_filename: str | None = None
    file_size_bytes: int
    mime_type: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    custody_log: list[dict[str, Any]] = Field(default_factory=list)
    is_immutable: bool
    verification_status: str
    investigation_id: uuid.UUID | None = None
    complaint_id: uuid.UUID | None = None
    website_inspection_id: uuid.UUID | None = None
    collected_by: str
    collected_at: datetime


class EvidenceListResponse(BaseModel):
    items: list[EvidenceRecordResponse]
    total: int
    page: int
    page_size: int


class EvidenceVerifyResponse(BaseModel):
    evidence_id: uuid.UUID
    expected_sha256: str
    actual_sha256: str
    integrity_verified: bool
    verification_mode: str


# --- Risk Assessments ---
class RiskAssessmentCreateRequest(BaseModel):
    risk_category: str = Field(default="general_cyber_fraud", min_length=2, max_length=128)
    investigation_id: uuid.UUID | None = None
    complaint_id: uuid.UUID | None = None
    indicator_id: uuid.UUID | None = None
    website_inspection_id: uuid.UUID | None = None


class RiskAssessmentResponse(BaseModel):
    id: uuid.UUID
    investigation_id: uuid.UUID | None = None
    complaint_id: uuid.UUID | None = None
    indicator_id: uuid.UUID | None = None
    risk_category: str
    risk_level: str
    supporting_indicators: list[dict[str, Any]] = Field(default_factory=list)
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)
    triggered_rules: list[dict[str, Any]] = Field(default_factory=list)
    explanation: str
    confidence_limitations: str
    verification_status: str
    assessed_by: str
    assessed_at: datetime


class RiskAssessmentListResponse(BaseModel):
    items: list[RiskAssessmentResponse]
    total: int
    page: int
    page_size: int


# --- Phase 2 Dashboard ---
class Phase2DashboardStats(BaseModel):
    source: str = "real"
    website_inspection_enabled: bool
    total_website_inspections: int
    blocked_unsafe_inspections: int
    total_payment_indicators: int
    shared_payment_indicators: int
    total_evidence_records: int
    total_risk_assessments: int
    risk_levels_breakdown: dict[str, int]
    timestamp: datetime
