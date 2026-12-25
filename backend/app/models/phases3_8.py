"""Phases 3-8 ORM models: AgentWorkflowRun, AgentFindingReview, IntelligenceMemoryEntry, MonitoringProfile, SecurityAlert, BackgroundTaskRecord."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AgentWorkflowRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted multi-agent orchestration run with shared state and handoffs."""

    __tablename__ = "agent_workflow_runs"
    __table_args__ = (
        Index("ix_agent_workflow_runs_status", "status"),
        Index("ix_agent_workflow_runs_investigation_id", "investigation_id"),
    )

    investigation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    inference_backend: Mapped[str] = mapped_column(
        String(64), default="deterministic_baseline", nullable=False
    )
    prompt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    state_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    handoffs_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    errors_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    started_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AgentFindingReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Human-in-the-loop review record for an individual agent finding."""

    __tablename__ = "agent_finding_reviews"
    __table_args__ = (
        Index("ix_agent_finding_reviews_run_id", "workflow_run_id"),
        Index("ix_agent_finding_reviews_decision", "review_decision"),
    )

    workflow_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    investigation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True
    )
    agent_role: Mapped[str] = mapped_column(String(32), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    finding_summary: Mapped[str] = mapped_column(Text, nullable=False)
    finding_payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False
    )
    review_decision: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )
    reviewer: Mapped[str | None] = mapped_column(String(128), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class IntelligenceMemoryEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Searchable intelligence memory separating verified records from AI notes."""

    __tablename__ = "intelligence_memory_entries"
    __table_args__ = (
        Index("ix_intel_memory_entry_type", "entry_type"),
        Index("ix_intel_memory_is_verified", "is_verified"),
    )

    entry_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    investigation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True
    )
    indicator_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("indicators.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)


class MonitoringProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Authorized defensive monitoring profile for explicitly approved public sources."""

    __tablename__ = "monitoring_profiles"
    __table_args__ = (Index("ix_monitoring_profiles_status", "status"),)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    approved_source: Mapped[str] = mapped_column(String(512), nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(64), default="approved_domain", nullable=False
    )
    schedule_label: Mapped[str] = mapped_column(
        String(64), default="manual", nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    reliability_rating: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False
    )
    collection_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    collection_history_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)


class SecurityAlert(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Deduplicated alert with severity, supporting evidence, assignment, and resolution."""

    __tablename__ = "security_alerts"
    __table_args__ = (
        Index("ix_security_alerts_status", "status"),
        Index("ix_security_alerts_severity", "severity"),
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    source_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    supporting_evidence_json: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )
    dedup_key: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True, index=True
    )
    assigned_to: Mapped[str | None] = mapped_column(String(128), nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class BackgroundTaskRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks asynchronous or Celery-dispatched background job lifecycle and retries."""

    __tablename__ = "background_task_records"
    __table_args__ = (Index("ix_bg_tasks_status", "status"),)

    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    execution_mode: Mapped[str] = mapped_column(
        String(32), default="local_async", nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
