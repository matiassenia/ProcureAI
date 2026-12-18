from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, Query
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.security import COOKIE
from app.api.audit_route import AuditedRoute
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_session
from app.infrastructure.models import UserRecord, AuditRecord, SessionRecord, RateBucketRecord
from app.infrastructure.security import (DUMMY_HASH, audit, check_password, consume_rate,
    create_user, issue_session, revoke_sessions, digest)

router = APIRouter(prefix="/api/v1", tags=["Seguridad M5"], route_class=AuditedRoute)


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_.@-]+$")
    password: SecretStr = Field(min_length=1, max_length=256)


class UserInput(LoginInput):
    role: str = Field(pattern="^(ADMIN|PROCUREMENT|REVIEWER|AUDITOR)$")


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(pattern="^(ADMIN|PROCUREMENT|REVIEWER|AUDITOR)$")
    active: bool
    password: SecretStr | None = Field(default=None, min_length=12, max_length=256)


def public_user(user):
    return {"id": str(user.id), "username": user.username, "role": user.role, "active": user.active}


@router.post("/auth/login")
def login(payload: LoginInput, request: Request, response: Response, session: Session = Depends(get_session)):
    settings = get_settings()
    origin = request.headers.get("origin")
    if origin and origin not in settings.cors_origins:
        raise HTTPException(403, "Origen no permitido.")
    session.info["correlation_id"] = request.state.correlation_id
    username = payload.username.lower()
    ip = request.client.host if request.client else "unknown"
    allowed_ip = consume_rate(session, "login-ip:" + ip, settings.login_max_attempts * 4, 900)
    allowed_user = consume_rate(session, "login-user:" + username, settings.login_max_attempts, 900)
    if not allowed_ip or not allowed_user:
        audit(session, "login", "authentication", "rate_limited")
        session.commit()
        raise HTTPException(429, "No se pudo iniciar sesión. Intente más tarde.", headers={"Retry-After": "900"})
    user = session.scalar(select(UserRecord).where(UserRecord.username == username))
    valid = check_password(user.password_hash if user else DUMMY_HASH, payload.password.get_secret_value())
    if not valid or not user or not user.active:
        audit(session, "login", "authentication", "denied")
        session.commit()
        raise HTTPException(401, "Usuario o contraseña incorrectos.")
    token, csrf = issue_session(session, user, settings.session_ttl_seconds)
    old_token = request.cookies.get(COOKIE)
    if old_token:
        session.execute(update(SessionRecord).where(SessionRecord.token_hash == digest(old_token)).values(revoked=True))
    session.execute(update(RateBucketRecord).where(RateBucketRecord.key == digest("login-user:" + username)).values(count=0))
    audit(session, "login", "authentication", user_id=user.id)
    session.commit()
    response.set_cookie(COOKIE, token, httponly=True, secure=settings.session_cookie_secure,
                        samesite="strict", max_age=settings.session_ttl_seconds, path="/")
    return {"user": public_user(user), "csrf_token": csrf}


@router.get("/auth/me")
def me(request: Request):
    return {"user": public_user(request.state.user), "csrf_token": digest("csrf:" + request.cookies[COOKIE])}


@router.post("/auth/logout")
def logout(request: Request, response: Response, session: Session = Depends(get_session)):
    request.state.login.revoked = True
    audit(session, "logout", "authentication")
    session.commit()
    response.delete_cookie(COOKIE, path="/")
    return {"status": "closed"}


@router.get("/admin/users")
def users(session: Session = Depends(get_session), offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    return {"items": [public_user(u) for u in session.scalars(select(UserRecord).order_by(UserRecord.username).offset(offset).limit(limit))]}


@router.get("/admin/config")
def configuration():
    settings = get_settings()
    # Consulta administrativa de configuración efectiva; cambios mediante entorno/reinicio.
    names = ("environment", "demo_fixtures_enabled", "session_cookie_secure", "session_ttl_seconds",
             "login_max_attempts", "rate_limit_per_minute", "max_document_bytes", "max_document_pages",
             "max_document_chars", "llm_max_calls_per_analysis", "llm_max_input_chars", "llm_max_tokens",
             "llm_max_retries", "llm_timeout_seconds", "otel_enabled", "langfuse_enabled")
    return {"source": "environment", "settings": {name: getattr(settings, name) for name in names}}


@router.post("/admin/users", status_code=201)
def add_user(payload: UserInput, session: Session = Depends(get_session)):
    if len(payload.password.get_secret_value()) < 12:
        raise HTTPException(422, "La contraseña requiere al menos 12 caracteres.")
    if session.scalar(select(UserRecord.id).where(UserRecord.username == payload.username.lower())):
        raise HTTPException(409, "El usuario ya existe.")
    user = create_user(session, payload.username, payload.password.get_secret_value(), payload.role)
    session.commit()
    return public_user(user)


@router.post("/admin/users/{user_id}")
def edit_user(user_id: UUID, payload: UserUpdate, request: Request, session: Session = Depends(get_session)):
    user = session.get(UserRecord, user_id)
    if not user:
        raise HTTPException(404, "Usuario no encontrado.")
    if user.id == request.state.user.id and (not payload.active or payload.role != "ADMIN"):
        raise HTTPException(409, "No puede retirar su propio acceso administrativo.")
    user.role, user.active = payload.role, payload.active
    if payload.password:
        from app.infrastructure.security import hasher
        user.password_hash = hasher.hash(payload.password.get_secret_value())
    revoke_sessions(session, user_id)
    session.commit()
    return public_user(user)


@router.post("/admin/users/{user_id}/revoke")
def revoke(user_id: UUID, session: Session = Depends(get_session)):
    revoke_sessions(session, user_id)
    audit(session, "sessions.revoke", str(user_id))
    session.commit()
    return {"status": "revoked"}


@router.get("/audit")
def history(session: Session = Depends(get_session), offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    return {"items": [{c.name: getattr(row, c.name) for c in row.__table__.columns} for row in
        session.scalars(select(AuditRecord).order_by(AuditRecord.created_at.desc(), AuditRecord.id).offset(offset).limit(limit))]}
