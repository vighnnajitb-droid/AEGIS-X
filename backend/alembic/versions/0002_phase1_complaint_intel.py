"""Phase 1 complaint intelligence schema extension.

Revision ID: 0002_phase1_complaint_intel
Revises: 0001_phase0_initial
Create Date: 2026-12-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase1_complaint_intel"
down_revision: Union[str, None] = "0001_phase0_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "complaint_imports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("stored_filename", sa.String(128), nullable=False, unique=True),
        sa.Column("file_extension", sa.String(16), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="previewed"),
        sa.Column("detected_columns", sa.JSON(), nullable=False),
        sa.Column("column_mapping", sa.JSON(), nullable=False),
        sa.Column("validation_warnings", sa.JSON(), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("imported_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("indicators_extracted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("imported_by", sa.String(128), nullable=False, server_default="system"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_complaint_imports_status", "complaint_imports", ["status"])
    op.create_index("ix_complaint_imports_file_sha256", "complaint_imports", ["file_sha256"])

    with op.batch_alter_table("complaints") as batch_op:
        batch_op.add_column(sa.Column("contact_phone", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("contact_email", sa.String(255), nullable=True))
        batch_op.add_column(sa.Column("source_row_number", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("extraction_status", sa.String(32), nullable=False, server_default="pending"))
        batch_op.add_column(sa.Column("raw_record_json", sa.JSON(), nullable=False, server_default="{}"))
        batch_op.add_column(sa.Column("import_id", sa.Uuid(as_uuid=True), nullable=True))
        batch_op.create_foreign_key(
            "fk_complaints_import_id",
            "complaint_imports",
            ["import_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index("ix_complaints_import_id", ["import_id"])

    with op.batch_alter_table("investigations") as batch_op:
        batch_op.add_column(sa.Column("notes_json", sa.JSON(), nullable=False, server_default="[]"))
        batch_op.add_column(sa.Column("activity_log_json", sa.JSON(), nullable=False, server_default="[]"))

    with op.batch_alter_table("indicators") as batch_op:
        batch_op.alter_column("investigation_id", existing_type=sa.Uuid(as_uuid=True), nullable=True)
        batch_op.add_column(sa.Column("original_value", sa.String(512), nullable=True))
        batch_op.add_column(sa.Column("normalized_value", sa.String(512), nullable=True))
        batch_op.add_column(sa.Column("extraction_method", sa.String(64), nullable=False, server_default="deterministic_regex"))
        batch_op.add_column(sa.Column("validation_status", sa.String(32), nullable=False, server_default="unverified"))
        batch_op.add_column(sa.Column("verification_status", sa.String(32), nullable=False, server_default="unverified_lead"))
        batch_op.add_column(sa.Column("extracted_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_indicators_normalized_value", ["normalized_value"])
        batch_op.create_index("ix_indicators_type_normalized", ["indicator_type", "normalized_value"])

    op.create_table(
        "complaint_indicators",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("complaint_id", sa.Uuid(as_uuid=True), sa.ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("indicator_id", sa.Uuid(as_uuid=True), sa.ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_field", sa.String(128), nullable=False),
        sa.Column("original_value", sa.String(512), nullable=False),
        sa.Column("extraction_method", sa.String(64), nullable=False, server_default="deterministic_regex"),
        sa.Column("evidence_excerpt", sa.String(255), nullable=True),
        sa.Column("extracted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("complaint_id", "indicator_id", "source_field", name="uq_complaint_indicator_field"),
    )
    op.create_index("ix_complaint_indicators_complaint_id", "complaint_indicators", ["complaint_id"])
    op.create_index("ix_complaint_indicators_indicator_id", "complaint_indicators", ["indicator_id"])


def downgrade() -> None:
    op.drop_table("complaint_indicators")
    with op.batch_alter_table("indicators") as batch_op:
        batch_op.drop_index("ix_indicators_type_normalized")
        batch_op.drop_index("ix_indicators_normalized_value")
        batch_op.drop_column("extracted_at")
        batch_op.drop_column("verification_status")
        batch_op.drop_column("validation_status")
        batch_op.drop_column("extraction_method")
        batch_op.drop_column("normalized_value")
        batch_op.drop_column("original_value")
    with op.batch_alter_table("investigations") as batch_op:
        batch_op.drop_column("activity_log_json")
        batch_op.drop_column("notes_json")
    with op.batch_alter_table("complaints") as batch_op:
        batch_op.drop_index("ix_complaints_import_id")
        batch_op.drop_constraint("fk_complaints_import_id", type_="foreignkey")
        batch_op.drop_column("import_id")
        batch_op.drop_column("raw_record_json")
        batch_op.drop_column("extraction_status")
        batch_op.drop_column("source_row_number")
        batch_op.drop_column("contact_email")
        batch_op.drop_column("contact_phone")
    op.drop_table("complaint_imports")
