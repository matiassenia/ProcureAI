"""Originales, páginas y ejecuciones del workflow documental M3."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    for column in (
        sa.Column("original_name", sa.String(120), nullable=True),
        sa.Column("content_type", sa.String(80), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("storage_backend", sa.String(20), nullable=True),
        sa.Column("storage_key", sa.String(64), nullable=True),
        sa.Column("text_status", sa.String(40), nullable=True),
        sa.Column("pages", postgresql.JSONB(), nullable=True),
        sa.Column("error_code", sa.String(80), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
    ):
        op.add_column("documents", column)
    op.create_table(
        "analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("current_node", sa.String(60), nullable=True),
        sa.Column("request", postgresql.JSONB(), nullable=False),
        sa.Column("events", postgresql.JSONB(), nullable=False),
        sa.Column("metrics", postgresql.JSONB(), nullable=False),
        sa.Column("result", postgresql.JSONB(), nullable=True),
        sa.Column("report", postgresql.JSONB(), nullable=True),
        sa.Column("drafts", postgresql.JSONB(), nullable=False),
        sa.Column("error", postgresql.JSONB(), nullable=True),
    )
    op.create_index("ix_analyses_status", "analyses", ["status"])
    op.create_table(
        "analysis_documents",
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("analyses.id"), primary_key=True),
        sa.Column("document_id", sa.String(120), sa.ForeignKey("documents.id"), primary_key=True),
        sa.Column("offer_id", sa.String(80), nullable=False),
        sa.Column("duplicate_of", sa.String(120), sa.ForeignKey("documents.id"), nullable=True),
    )


def downgrade():
    op.drop_table("analysis_documents")
    op.drop_index("ix_analyses_status", table_name="analyses")
    op.drop_table("analyses")
    for name in ("received_at", "error_code", "pages", "text_status", "storage_key", "storage_backend",
                 "size_bytes", "content_type", "original_name"):
        op.drop_column("documents", name)
