"""M5: identidad, sesiones y auditoría protegida; históricos sin atribución retroactiva."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = "0004"
down_revision = "0003"
branch_labels = depends_on = None


def upgrade():
    op.create_table("users", sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("username", sa.String(80), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text(), nullable=False), sa.Column("role", sa.String(20), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("role IN ('ADMIN','PROCUREMENT','REVIEWER','AUDITOR')", name="valid_user_role"))
    op.create_table("sessions", sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("csrf_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False), sa.Column("revoked", sa.Boolean(), nullable=False))
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])
    op.create_table("rate_buckets", sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("window", sa.Integer(), nullable=False), sa.Column("count", sa.Integer(), nullable=False))
    op.create_table("audit_events", sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("action", sa.String(80), nullable=False), sa.Column("resource", sa.String(200), nullable=False),
        sa.Column("result", sa.String(30), nullable=False), sa.Column("correlation_id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_audit_events_user_id", "audit_events", ["user_id"])
    op.create_index("ix_audit_events_correlation_id", "audit_events", ["correlation_id"])
    op.add_column("reviews", sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")))
    op.execute("""CREATE FUNCTION forbid_history_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'historical records are append-only'; END $$""")
    for table in ("audit_events", "reviews", "analysis_versions", "evaluations"):
        op.execute(f"CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE OR TRUNCATE ON {table} FOR EACH STATEMENT EXECUTE FUNCTION forbid_history_mutation()")


def downgrade():
    for table in ("audit_events", "reviews", "analysis_versions", "evaluations"):
        op.execute(f"DROP TRIGGER immutable_history ON {table}")
    op.execute("DROP FUNCTION forbid_history_mutation()")
    op.drop_column("reviews", "user_id")
    for table in ("audit_events", "rate_buckets", "sessions", "users"):
        op.drop_table(table)
