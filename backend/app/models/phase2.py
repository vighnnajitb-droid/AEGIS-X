"""Phase 2 ORM models: WebsiteInspection, EvidenceRecord, ExplainableRiskAssessment."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class WebsiteInspection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Controlled passive metadata inspection record for a URL or domain."""

    __tablename__ = "website_inspections"
    __table_args__ = (
        Index("ix_website_inspections_status", "status"),
        Index("ix_website_inspections_hostname", "hostname"),
    )

    indicator_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("indicators.id", ondelete="SET NULL"), nullable=True
    )
    investigation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True
    )
    submitted_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    normalized_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    hostname: Mapped[str | None] = mapped_column(String(255), nullable=True)
    scheme: Mapped[str | None] = mapped_column(String(16), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    http_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    final_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    redirect_chain_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    response_headers_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    response_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    observable_characteristics_json: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )
    suspicious_patterns_json: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified_observation", nullable=False
    )
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    inspected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class EvidenceRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable hashed evidence item with chain-of-custody audit metadata."""

    __tablename__ = "evidence_records"
    __table_args__ = (
        Index("ix_evidence_records_sha256", "sha256_hash"),
        Index("ix_evidence_records_type", "evidence_type"),
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    collection_method: Mapped[str] = mapped_column(String(64), nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stored_filename: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True
    )
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)

    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    custody_log_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_immutable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="collected_unverified", nullable=False
    )

    investigation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True
    )
    complaint_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True
    )
    website_inspection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("website_inspections.id", ondelete="SET NULL"), nullable=True
    )

    collected_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class ExplainableRiskAssessment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Deterministic, explainable risk assessment record (never proof of criminality)."""

    __tablename__ = "explainable_risk_assessments"
    __table_args__ = (
        Index("ix_explainable_risk_level", "risk_level"),
        Index("ix_explainable_risk_category", "risk_category"),
    )

    investigation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True
    )
    complaint_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True
    )
    indicator_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("indicators.id", ondelete="SET NULL"), nullable=True
    )

    risk_category: Mapped[str] = mapped_column(String(128), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False)
    supporting_indicators_json: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    evidence_references_json: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    triggered_rules_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    confidence_limitations: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified_assessment", nullable=False
    )
    assessed_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
