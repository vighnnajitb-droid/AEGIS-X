"""Phases 3-8 full platform schema extension.

Revision ID: 0004_phases3_8_full_platform
Revises: 0003_phase2_web_payment_intel
Create Date: 2026-12-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_phases3_8_full_platform"
down_revision: Union[str, None] = "0003_phase2_web_payment_intel"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_workflow_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("inference_backend", sa.String(64), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("state_json", sa.JSON(), nullable=False),
        sa.Column("handoffs_json", sa.JSON(), nullable=False),
        sa.Column("errors_json", sa.JSON(), nullable=False),
        sa.Column("started_by", sa.String(128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_workflow_runs_status", "agent_workflow_runs", ["status"])
    op.create_index("ix_agent_workflow_runs_investigation_id", "agent_workflow_runs", ["investigation_id"])

    op.create_table(
        "agent_finding_reviews",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("workflow_run_id", sa.Uuid(as_uuid=True), sa.ForeignKey("agent_workflow_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("agent_role", sa.String(32), nullable=False),
        sa.Column("agent_name", sa.String(64), nullable=False),
        sa.Column("finding_summary", sa.Text(), nullable=False),
        sa.Column("finding_payload_json", sa.JSON(), nullable=False),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("review_decision", sa.String(32), nullable=False),
        sa.Column("reviewer", sa.String(128), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_finding_reviews_run_id", "agent_finding_reviews", ["workflow_run_id"])
    op.create_index("ix_agent_finding_reviews_decision", "agent_finding_reviews", ["review_decision"])

    op.create_table(
        "intelligence_memory_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("entry_type", sa.String(64), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_reference", sa.String(255), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("tags_json", sa.JSON(), nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("indicator_id", sa.Uuid(as_uuid=True), sa.ForeignKey("indicators.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_intel_memory_entry_type", "intelligence_memory_entries", ["entry_type"])
    op.create_index("ix_intel_memory_is_verified", "intelligence_memory_entries", ["is_verified"])

    op.create_table(
        "monitoring_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("approved_source", sa.String(512), nullable=False),
        sa.Column("source_type", sa.String(64), nullable=False),
        sa.Column("schedule_label", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("reliability_rating", sa.String(32), nullable=False),
        sa.Column("collection_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("collection_history_json", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_monitoring_profiles_status", "monitoring_profiles", ["status"])

    op.create_table(
        "security_alerts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("source_reference", sa.String(255), nullable=False),
        sa.Column("supporting_evidence_json", sa.JSON(), nullable=False),
        sa.Column("dedup_key", sa.String(128), unique=True, nullable=True),
        sa.Column("assigned_to", sa.String(128), nullable=True),
        sa.Column("acknowledged_by", sa.String(128), nullable=True),
        sa.Column("resolved_by", sa.String(128), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_security_alerts_status", "security_alerts", ["status"])
    op.create_index("ix_security_alerts_severity", "security_alerts", ["severity"])

    op.create_table(
        "background_task_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("task_type", sa.String(64), nullable=False),
        sa.Column("execution_mode", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_by", sa.String(128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_bg_tasks_status", "background_task_records", ["status"])


def downgrade() -> None:
    op.drop_table("background_task_records")
    op.drop_table("security_alerts")
    op.drop_table("monitoring_profiles")
    op.drop_table("intelligence_memory_entries")
    op.drop_table("agent_finding_reviews")
    op.drop_table("agent_workflow_runs")
