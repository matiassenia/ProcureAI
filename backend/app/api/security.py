import secrets
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.infrastructure.config import get_settings
from app.infrastructure.database import get_session
from app.infrastructure.models import SessionRecord, UserRecord
from app.infrastructure.security import audit, consume_rate, digest

COOKIE = "procureai_session"


def authorize(request: Request, session: Session = Depends(get_session)):
    session.info.pop("user_id", None)
    path = request.url.path
    if not path.startswith("/api/") or path == "/api/v1/auth/login":
        return
    settings = get_settings()
    request.state.audit_session = session
    session.info["correlation_id"] = request.state.correlation_id
    token = request.cookies.get(COOKIE, "")
    login = session.get(SessionRecord, digest(token)) if token else None
    user = session.get(UserRecord, login.user_id) if login else None
    if not login or login.revoked or login.expires_at <= datetime.now(timezone.utc) or not user or not user.active:
        audit(session, "access", "protected_api", "unauthenticated")
        session.commit()
        raise HTTPException(401, "Autenticación requerida.")
    request.state.user = user
    request.state.login = login
    session.info["user_id"] = user.id
    if path != "/api/v1/auth/logout" and not consume_rate(session, "http:" + str(user.id), settings.rate_limit_per_minute):
        audit(session, "access", "protected_api", "rate_limited")
        session.commit()
        raise HTTPException(429, "Límite de solicitudes alcanzado.", headers={"Retry-After": "60"})
    write = request.method not in ("GET", "HEAD", "OPTIONS")
    if write:
        csrf = request.headers.get("X-CSRF-Token", "")
        if not csrf or not secrets.compare_digest(digest(csrf), login.csrf_hash):
            audit(session, "access", "protected_api", "csrf_denied")
            session.commit()
            raise HTTPException(403, "Token CSRF inválido.")
    permitted = True
    if "/admin/" in path:
        permitted = user.role == "ADMIN"
    elif path == "/api/v1/audit":
        permitted = user.role in ("ADMIN", "AUDITOR")
    elif path.startswith("/api/v1/ai/quality"):
        permitted = user.role == "ADMIN"
    elif path == "/api/v1/ai/assistant":
        # Consulta de lectura enviada por POST; conserva CSRF, sesión y rate limit M5.
        permitted = user.role in ("ADMIN", "PROCUREMENT", "REVIEWER", "AUDITOR")
    elif write and not path.startswith("/api/v1/auth/"):
        review = path.endswith(("/corrections", "/decisions"))
        permitted = user.role in (("ADMIN", "REVIEWER") if review else ("ADMIN", "PROCUREMENT"))
    if not permitted:
        audit(session, "access", "protected_api", "forbidden")
        session.commit()
        raise HTTPException(403, "Permisos insuficientes.")
    # Persistir el contador antes de iniciar la operación comercial.
    session.commit()
