"""Phase 2 Website & Payment Intelligence Engine schema.

Revision ID: 0003_phase2_web_payment_intel
Revises: 0002_phase1_complaint_intel
Create Date: 2026-12-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_phase2_web_payment_intel"
down_revision: Union[str, None] = "0002_phase1_complaint_intel"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "website_inspections",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("indicator_id", sa.Uuid(as_uuid=True), sa.ForeignKey("indicators.id", ondelete="SET NULL"), nullable=True),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("submitted_url", sa.String(1024), nullable=False),
        sa.Column("normalized_url", sa.String(1024), nullable=True),
        sa.Column("hostname", sa.String(255), nullable=True),
        sa.Column("scheme", sa.String(16), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("http_status_code", sa.Integer(), nullable=True),
        sa.Column("final_url", sa.String(1024), nullable=True),
        sa.Column("redirect_chain_json", sa.JSON(), nullable=False),
        sa.Column("response_headers_json", sa.JSON(), nullable=False),
        sa.Column("response_size_bytes", sa.Integer(), nullable=True),
        sa.Column("page_title", sa.String(255), nullable=True),
        sa.Column("observable_characteristics_json", sa.JSON(), nullable=False),
        sa.Column("suspicious_patterns_json", sa.JSON(), nullable=False),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("requested_by", sa.String(128), nullable=False),
        sa.Column("inspected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_website_inspections_status", "website_inspections", ["status"])
    op.create_index("ix_website_inspections_hostname", "website_inspections", ["hostname"])

    op.create_table(
        "evidence_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("evidence_type", sa.String(64), nullable=False),
        sa.Column("source_reference", sa.String(255), nullable=False),
        sa.Column("collection_method", sa.String(64), nullable=False),
        sa.Column("sha256_hash", sa.String(64), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=True),
        sa.Column("stored_filename", sa.String(128), unique=True, nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("mime_type", sa.String(128), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("custody_log_json", sa.JSON(), nullable=False),
        sa.Column("is_immutable", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("complaint_id", sa.Uuid(as_uuid=True), sa.ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True),
        sa.Column("website_inspection_id", sa.Uuid(as_uuid=True), sa.ForeignKey("website_inspections.id", ondelete="SET NULL"), nullable=True),
        sa.Column("collected_by", sa.String(128), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_evidence_records_sha256", "evidence_records", ["sha256_hash"])
    op.create_index("ix_evidence_records_type", "evidence_records", ["evidence_type"])

    op.create_table(
        "explainable_risk_assessments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("complaint_id", sa.Uuid(as_uuid=True), sa.ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True),
        sa.Column("indicator_id", sa.Uuid(as_uuid=True), sa.ForeignKey("indicators.id", ondelete="SET NULL"), nullable=True),
        sa.Column("risk_category", sa.String(128), nullable=False),
        sa.Column("risk_level", sa.String(32), nullable=False),
        sa.Column("supporting_indicators_json", sa.JSON(), nullable=False),
        sa.Column("evidence_references_json", sa.JSON(), nullable=False),
        sa.Column("triggered_rules_json", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("confidence_limitations", sa.Text(), nullable=False),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("assessed_by", sa.String(128), nullable=False),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_explainable_risk_level", "explainable_risk_assessments", ["risk_level"])
    op.create_index("ix_explainable_risk_category", "explainable_risk_assessments", ["risk_category"])


def downgrade() -> None:
    op.drop_table("explainable_risk_assessments")
    op.drop_table("evidence_records")
    op.drop_table("website_inspections")
