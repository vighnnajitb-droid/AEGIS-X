"""Initial Phase 0 foundational schema.

Creates all 12 core Phase 0 tables in strict foreign-key dependency order so
subsequent migrations (0002 -> 0003 -> 0004) succeed on a completely empty
PostgreSQL or SQLite database.

Revision ID: 0001_phase0_initial
Revises:
Create Date: 2026-12-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_phase0_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(name: str) -> bool:
    return name in sa.inspect(op.get_bind()).get_table_names()


def upgrade() -> None:
    if not _table_exists("roles"):
        op.create_table(
            "roles",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("name", sa.String(64), nullable=False, unique=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("permissions", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_roles_name", "roles", ["name"], unique=True)

    if not _table_exists("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("email", sa.String(255), nullable=False, unique=True),
            sa.Column("full_name", sa.String(255), nullable=False),
            sa.Column("hashed_password", sa.String(255), nullable=False),
            sa.Column("badge_id", sa.String(64), nullable=True, unique=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column(
                "role_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("roles.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)
        op.create_index("ix_users_role_id", "users", ["role_id"])
        op.create_index("ix_users_is_active", "users", ["is_active"])

    if not _table_exists("complaints"):
        op.create_table(
            "complaints",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("reference_number", sa.String(64), nullable=False, unique=True),
            sa.Column("source", sa.String(64), nullable=False, server_default="NCRP"),
            sa.Column("category", sa.String(128), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("status", sa.String(32), nullable=False, server_default="intake"),
            sa.Column("reported_loss_amount", sa.Numeric(14, 2), nullable=True),
            sa.Column("currency", sa.String(8), nullable=False, server_default="INR"),
            sa.Column("incident_timestamp", sa.DateTime(timezone=True), nullable=True),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_complaints_reference_number", "complaints", ["reference_number"], unique=True)
        op.create_index("ix_complaints_status", "complaints", ["status"])
        op.create_index("ix_complaints_category", "complaints", ["category"])

    if not _table_exists("investigations"):
        op.create_table(
            "investigations",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("case_number", sa.String(64), nullable=False, unique=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("status", sa.String(32), nullable=False, server_default="open"),
            sa.Column("priority", sa.String(32), nullable=False, server_default="medium"),
            sa.Column(
                "complaint_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("complaints.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "lead_investigator_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_investigations_case_number", "investigations", ["case_number"], unique=True)
        op.create_index("ix_investigations_status", "investigations", ["status"])
        op.create_index("ix_investigations_priority", "investigations", ["priority"])
        op.create_index("ix_investigations_lead_investigator_id", "investigations", ["lead_investigator_id"])

    if not _table_exists("indicators"):
        op.create_table(
            "indicators",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("indicator_type", sa.String(64), nullable=False),
            sa.Column("value", sa.String(512), nullable=False),
            sa.Column("confidence_score", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("source_type", sa.String(64), nullable=False, server_default="manual"),
            sa.Column("enrichment_data", sa.JSON(), nullable=False),
            sa.Column(
                "investigation_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("investigations.id", ondelete="SET NULL"),
                nullable=False,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_indicators_value", "indicators", ["value"])
        op.create_index("ix_indicators_type_value", "indicators", ["indicator_type", "value"])
        op.create_index("ix_indicators_investigation_id", "indicators", ["investigation_id"])

    if not _table_exists("evidence"):
        op.create_table(
            "evidence",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("evidence_type", sa.String(64), nullable=False),
            sa.Column("storage_uri", sa.String(512), nullable=True),
            sa.Column("sha256_hash", sa.String(64), nullable=False),
            sa.Column("collected_by", sa.String(128), nullable=False),
            sa.Column("custody_log", sa.JSON(), nullable=False),
            sa.Column(
                "investigation_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("investigations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_evidence_investigation_id", "evidence", ["investigation_id"])
        op.create_index("ix_evidence_sha256_hash", "evidence", ["sha256_hash"])

    if not _table_exists("reports"):
        op.create_table(
            "reports",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("report_type", sa.String(64), nullable=False, server_default="preliminary"),
            sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
            sa.Column("content_markdown", sa.Text(), nullable=False),
            sa.Column("generated_by", sa.String(128), nullable=False),
            sa.Column(
                "investigation_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("investigations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_reports_investigation_id", "reports", ["investigation_id"])
        op.create_index("ix_reports_status", "reports", ["status"])

    if not _table_exists("intelligence_sources"):
        op.create_table(
            "intelligence_sources",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("name", sa.String(128), nullable=False, unique=True),
            sa.Column("source_kind", sa.String(64), nullable=False),
            sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("endpoint_url", sa.String(512), nullable=True),
            sa.Column("configuration_notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_intelligence_sources_name", "intelligence_sources", ["name"], unique=True)

    if not _table_exists("threat_relationships"):
        op.create_table(
            "threat_relationships",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "source_indicator_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("indicators.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "target_indicator_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("indicators.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("relationship_type", sa.String(64), nullable=False),
            sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
            sa.Column("evidence_summary", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_threat_rel_source", "threat_relationships", ["source_indicator_id"])
        op.create_index("ix_threat_rel_target", "threat_relationships", ["target_indicator_id"])

    if not _table_exists("risk_assessments"):
        op.create_table(
            "risk_assessments",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "investigation_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("investigations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("overall_score", sa.Float(), nullable=False),
            sa.Column("severity_band", sa.String(32), nullable=False),
            sa.Column("rationale", sa.Text(), nullable=False),
            sa.Column("factors", sa.JSON(), nullable=False),
            sa.Column("requires_human_approval", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_risk_assessments_investigation_id", "risk_assessments", ["investigation_id"])

    if not _table_exists("agent_executions"):
        op.create_table(
            "agent_executions",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("agent_name", sa.String(64), nullable=False),
            sa.Column("workflow_run_id", sa.String(64), nullable=True),
            sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
            sa.Column("is_demonstration", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("input_payload", sa.JSON(), nullable=False),
            sa.Column("output_payload", sa.JSON(), nullable=False),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_agent_executions_agent_name", "agent_executions", ["agent_name"])
        op.create_index("ix_agent_executions_workflow_run_id", "agent_executions", ["workflow_run_id"])
        op.create_index("ix_agent_executions_status", "agent_executions", ["status"])

    if not _table_exists("audit_events"):
        op.create_table(
            "audit_events",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "actor_user_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("action", sa.String(128), nullable=False),
            sa.Column("resource_type", sa.String(64), nullable=False),
            sa.Column("resource_id", sa.String(128), nullable=True),
            sa.Column("outcome", sa.String(32), nullable=False, server_default="success"),
            sa.Column("details", sa.Text(), nullable=True),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_audit_events_action", "audit_events", ["action"])
        op.create_index("ix_audit_events_occurred_at", "audit_events", ["occurred_at"])


def downgrade() -> None:
    for table_name in (
        "audit_events",
        "agent_executions",
        "risk_assessments",
        "threat_relationships",
        "intelligence_sources",
        "reports",
        "evidence",
        "indicators",
        "investigations",
        "complaints",
        "users",
        "roles",
    ):
        if _table_exists(table_name):
            op.drop_table(table_name)
