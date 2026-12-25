"""Investigation workflow models: ComplaintImport, Complaint, Investigation, Indicator, ComplaintIndicator, Evidence, Report."""

from datetime import datetime, timezone
from typing import List
import uuid

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ComplaintImport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks uploaded CSV/XLSX complaint files and import processing summaries."""

    __tablename__ = "complaint_imports"
    __table_args__ = (
        Index("ix_complaint_imports_status", "status"),
        Index("ix_complaint_imports_file_sha256", "file_sha256"),
    )

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    file_extension: Mapped[str] = mapped_column(String(16), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="previewed", nullable=False)

    detected_columns: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    column_mapping: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    validation_warnings: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    total_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    imported_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    indicators_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    imported_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    complaints: Mapped[List["Complaint"]] = relationship(
        "Complaint", back_populates="source_import"
    )


class Complaint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Cybercrime complaint record (e.g., NCRP intake)."""

    __tablename__ = "complaints"
    __table_args__ = (
        Index("ix_complaints_status", "status"),
        Index("ix_complaints_category", "category"),
        Index("ix_complaints_import_id", "import_id"),
    )

    reference_number: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(String(64), default="NCRP", nullable=False)
    category: Mapped[str] = mapped_column(String(128), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="intake", nullable=False)
    reported_loss_amount: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    incident_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    contact_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extraction_status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )
    raw_record_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    import_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("complaint_imports.id", ondelete="SET NULL"), nullable=True
    )
    source_import: Mapped["ComplaintImport | None"] = relationship(
        "ComplaintImport", back_populates="complaints"
    )
    investigations: Mapped[List["Investigation"]] = relationship(
        "Investigation", back_populates="complaint"
    )
    indicator_links: Mapped[List["ComplaintIndicator"]] = relationship(
        "ComplaintIndicator", back_populates="complaint", cascade="all, delete-orphan"
    )


class Investigation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Formal cyber investigation case."""

    __tablename__ = "investigations"
    __table_args__ = (
        Index("ix_investigations_status", "status"),
        Index("ix_investigations_priority", "priority"),
        Index("ix_investigations_lead_investigator_id", "lead_investigator_id"),
    )

    case_number: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    notes_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    activity_log_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    complaint_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True
    )
    lead_investigator_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    complaint: Mapped["Complaint | None"] = relationship(
        "Complaint", back_populates="investigations"
    )
    indicators: Mapped[List["Indicator"]] = relationship(
        "Indicator", back_populates="investigation"
    )
    evidence_items: Mapped[List["Evidence"]] = relationship(
        "Evidence", back_populates="investigation", cascade="all, delete-orphan"
    )
    risk_assessments: Mapped[List["RiskAssessment"]] = relationship(
        "RiskAssessment", back_populates="investigation", cascade="all, delete-orphan"
    )
    reports: Mapped[List["Report"]] = relationship(
        "Report", back_populates="investigation", cascade="all, delete-orphan"
    )


class Indicator(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Extracted digital indicator (URL, domain, IP, email, phone, UPI, social, payment ref)."""

    __tablename__ = "indicators"
    __table_args__ = (
        Index("ix_indicators_type_value", "indicator_type", "value"),
        Index("ix_indicators_type_normalized", "indicator_type", "normalized_value"),
        Index("ix_indicators_investigation_id", "investigation_id"),
    )

    indicator_type: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    original_value: Mapped[str | None] = mapped_column(String(512), nullable=True)
    normalized_value: Mapped[str | None] = mapped_column(
        String(512), nullable=True, index=True
    )
    confidence_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), default="manual", nullable=False)
    extraction_method: Mapped[str] = mapped_column(
        String(64), default="deterministic_regex", nullable=False
    )
    validation_status: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified_lead", nullable=False
    )
    extracted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    enrichment_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    investigation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True
    )
    investigation: Mapped["Investigation | None"] = relationship(
        "Investigation", back_populates="indicators"
    )
    complaint_links: Mapped[List["ComplaintIndicator"]] = relationship(
        "ComplaintIndicator", back_populates="indicator", cascade="all, delete-orphan"
    )


class ComplaintIndicator(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Association linking an extracted Indicator back to its source Complaint and field."""

    __tablename__ = "complaint_indicators"
    __table_args__ = (
        UniqueConstraint(
            "complaint_id",
            "indicator_id",
            "source_field",
            name="uq_complaint_indicator_field",
        ),
        Index("ix_complaint_indicators_complaint_id", "complaint_id"),
        Index("ix_complaint_indicators_indicator_id", "indicator_id"),
    )

    complaint_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False
    )
    indicator_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False
    )
    source_field: Mapped[str] = mapped_column(String(128), nullable=False)
    original_value: Mapped[str] = mapped_column(String(512), nullable=False)
    extraction_method: Mapped[str] = mapped_column(
        String(64), default="deterministic_regex", nullable=False
    )
    evidence_excerpt: Mapped[str | None] = mapped_column(String(255), nullable=True)
    extracted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    complaint: Mapped["Complaint"] = relationship(
        "Complaint", back_populates="indicator_links"
    )
    indicator: Mapped["Indicator"] = relationship(
        "Indicator", back_populates="complaint_links"
    )


class Evidence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Cryptographically hashed digital evidence artifact with chain-of-custody metadata."""

    __tablename__ = "evidence"
    __table_args__ = (
        Index("ix_evidence_investigation_id", "investigation_id"),
        Index("ix_evidence_sha256_hash", "sha256_hash"),
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    collected_by: Mapped[str] = mapped_column(String(128), nullable=False)
    custody_log: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    investigation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False
    )
    investigation: Mapped["Investigation"] = relationship(
        "Investigation", back_populates="evidence_items"
    )


class Report(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Explainable investigation intelligence report."""

    __tablename__ = "reports"
    __table_args__ = (
        Index("ix_reports_investigation_id", "investigation_id"),
        Index("ix_reports_status", "status"),
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    report_type: Mapped[str] = mapped_column(String(64), default="preliminary", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    generated_by: Mapped[str] = mapped_column(String(128), nullable=False)

    investigation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False
    )
    investigation: Mapped["Investigation"] = relationship(
        "Investigation", back_populates="reports"
    )
