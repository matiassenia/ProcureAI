"""Identidad de una sola organización. Ningún secreto forma parte de la auditoría."""
import hashlib
import secrets
import time
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError, InvalidHashError
from sqlalchemy import case, event, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.models import AuditRecord, UserRecord, SessionRecord, RateBucketRecord

hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, type=Type.ID)
# Hash aleatorio por proceso: mismo trabajo Argon2 para usuarios inexistentes.
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))
ROLES = ("ADMIN", "PROCUREMENT", "REVIEWER", "AUDITOR")


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def check_password(encoded, password):
    try:
        return hasher.verify(encoded, password)
    except (VerificationError, InvalidHashError):
        return False


def create_user(session, username, password, role):
    if role not in ROLES or not 12 <= len(password) <= 256:
        raise ValueError("Rol inválido o contraseña fuera de 12–256 caracteres")
    user = UserRecord(id=uuid4(), username=username.strip().lower(), password_hash=hasher.hash(password), role=role, active=True)
    session.add(user)
    session.flush()
    return user


def audit(session, action, resource, result="success", user_id=None, correlation_id=None):
    session.add(AuditRecord(id=uuid4(), action=action, resource=resource, result=result,
        user_id=user_id if user_id is not None else session.info.get("user_id"),
        correlation_id=correlation_id or session.info.get("correlation_id") or str(uuid4())))


def consume_rate(session, key, limit, seconds=60):
    """Contador atómico PostgreSQL compartido entre workers; no confía en X-Forwarded-For."""
    window = int(time.time()) // seconds
    stmt = insert(RateBucketRecord).values(key=digest(key), window=window, count=1)
    stmt = stmt.on_conflict_do_update(index_elements=[RateBucketRecord.key], set_={
        "window": window,
        "count": case((RateBucketRecord.window == window, RateBucketRecord.count + 1), else_=1),
    }).returning(RateBucketRecord.count)
    return session.scalar(stmt) <= limit


def issue_session(session, user, ttl):
    token = secrets.token_urlsafe(32)
    csrf = digest("csrf:" + token)
    session.add(SessionRecord(token_hash=digest(token), csrf_hash=digest(csrf), user_id=user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl), revoked=False))
    return token, csrf


def revoke_sessions(session, user_id):
    session.execute(update(SessionRecord).where(SessionRecord.user_id == user_id).values(revoked=True))


@event.listens_for(Session, "before_flush")
def audit_changes(session, flush_context, instances):
    # Se inserta en la misma transacción que la modificación, incluso con commits internos M3/M4.
    if not session.info.get("user_id"):
        return
    tracked = {"documents", "evaluations", "analyses", "requisitions", "reviews", "analysis_versions", "users", "analysis_jobs"}
    for record in list(session.new) + list(session.dirty):
        if record.__tablename__ in tracked and (record in session.new or session.is_modified(record, include_collections=False)):
            audit(session, f"{record.__tablename__}.{'create' if record in session.new else 'update'}",
                  str(getattr(record, "id", getattr(record, "analysis_id", "unknown"))))
