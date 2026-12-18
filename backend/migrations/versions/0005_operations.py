"""Trabajos durables M6."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("analysis_jobs",
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("analyses.id"), primary_key=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("token", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("checkpoint", postgresql.JSONB(), nullable=False),
        sa.Column("history", postgresql.JSONB(), nullable=False),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True))
    op.create_index("ix_analysis_jobs_status", "analysis_jobs", ["status"])
    # Recuperar también solicitudes M3/M5 interrumpidas, sin publicar snapshots parciales.
    op.execute("INSERT INTO analysis_jobs (analysis_id,status,checkpoint,history) SELECT id,'pending','{}','[]' FROM analyses WHERE status IN ('queued','running')")


def downgrade():
    op.drop_table("analysis_jobs")
