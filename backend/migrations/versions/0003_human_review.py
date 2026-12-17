"""Requisiciones, versiones y revisión humana M4."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("requisitions",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("technical_requirement", pg.JSONB(), nullable=False),
        sa.Column("comparison_currency", sa.String(3), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("ix_requisitions_status", "requisitions", ["status"])
    op.add_column("analyses", sa.Column("requisition_id", pg.UUID(as_uuid=True), sa.ForeignKey("requisitions.id"), nullable=True))
    op.create_index("ix_analyses_requisition_id", "analyses", ["requisition_id"])
    op.add_column("analyses", sa.Column("revision", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("analyses", sa.Column("review_state", sa.String(40), nullable=False, server_default="pending_review"))
    op.create_table("analysis_versions",
        sa.Column("analysis_id", pg.UUID(as_uuid=True), sa.ForeignKey("analyses.id"), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("id", pg.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("result", pg.JSONB(), nullable=False),
        sa.Column("report", pg.JSONB(), nullable=False),
        sa.Column("drafts", pg.JSONB(), nullable=False))
    op.create_table("reviews",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("analysis_id", pg.UUID(as_uuid=True), sa.ForeignKey("analyses.id"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("evaluation_version", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("state", sa.String(40), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("changes", pg.JSONB(), nullable=False),
        sa.Column("actor", sa.String(40), nullable=False, server_default="development_environment"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("ix_reviews_analysis_id", "reviews", ["analysis_id"])
    # Conservar los resultados M3 ya completados como versión inicial, sin reextraerlos.
    op.execute("""INSERT INTO analysis_versions (analysis_id, version, id, result, report, drafts, created_at)
        SELECT id, 1, id, result, report, drafts, updated_at FROM analyses
        WHERE status = 'pending_human_review' AND result IS NOT NULL AND report IS NOT NULL""")


def downgrade():
    op.drop_index("ix_reviews_analysis_id", table_name="reviews")
    op.drop_table("reviews")
    op.drop_table("analysis_versions")
    op.drop_column("analyses", "review_state")
    op.drop_column("analyses", "revision")
    op.drop_index("ix_analyses_requisition_id", table_name="analyses")
    op.drop_column("analyses", "requisition_id")
    op.drop_index("ix_requisitions_status", table_name="requisitions")
    op.drop_table("requisitions")
