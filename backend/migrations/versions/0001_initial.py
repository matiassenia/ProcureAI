"""Documentos y evaluaciones trazables de fixtures."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "documents",
        sa.Column("id", sa.String(120), primary_key=True),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
    )
    op.create_index("ix_documents_sha256", "documents", ["sha256"])
    op.create_table(
        "evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
    )
    op.create_table(
        "evaluation_documents",
        sa.Column("evaluation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("evaluations.id"), primary_key=True),
        sa.Column("document_id", sa.String(120), sa.ForeignKey("documents.id"), primary_key=True),
        sa.Column("duplicate_of", sa.String(120), sa.ForeignKey("documents.id"), nullable=True),
    )


def downgrade():
    op.drop_table("evaluation_documents")
    op.drop_table("evaluations")
    op.drop_index("ix_documents_sha256", table_name="documents")
    op.drop_table("documents")
