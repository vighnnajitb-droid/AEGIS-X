"""Threat intelligence & agent models: IntelligenceSource, ThreatRelationship, RiskAssessment, AgentExecution."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class IntelligenceSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configured external or local threat intelligence feed/provider."""

    __tablename__ = "intelligence_sources"

    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    source_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    endpoint_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    configuration_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ThreatRelationship(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Relational edge between two threat entities or indicators."""

    __tablename__ = "threat_relationships"
    __table_args__ = (
        Index("ix_threat_rel_source", "source_indicator_id"),
        Index("ix_threat_rel_target", "target_indicator_id"),
    )

    source_indicator_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False
    )
    target_indicator_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False
    )
    relationship_type: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evidence_summary: Mapped[str | None] = mapped_column(Text, nullable=True)


class RiskAssessment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured risk scoring and explainability record for an investigation."""

    __tablename__ = "risk_assessments"
    __table_args__ = (Index("ix_risk_assessments_investigation_id", "investigation_id"),)

    investigation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    severity_band: Mapped[str] = mapped_column(String(32), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    factors: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    requires_human_approval: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    investigation: Mapped["Investigation"] = relationship(  # type: ignore[name-defined]
        "Investigation", back_populates="risk_assessments"
    )


class AgentExecution(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Audit and telemetry record for an AI agent execution."""

    __tablename__ = "agent_executions"
    __table_args__ = (
        Index("ix_agent_executions_agent_name", "agent_name"),
        Index("ix_agent_executions_status", "status"),
    )

    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    workflow_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    is_demonstration: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    input_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    output_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
