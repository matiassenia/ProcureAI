import json
import logging
import secrets
from datetime import datetime, timezone, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.infrastructure.models import UserRecord, SessionRecord, AuditRecord
from app.infrastructure.security import create_user, digest, check_password
from app.infrastructure.config import Settings, get_settings
from app.infrastructure.http_observability import SafeJSONFormatter


def register(session, role="ADMIN", username=None):
    password = secrets.token_urlsafe(24)
    user = create_user(session, username or f"user-{uuid4()}", password, role)
    session.commit()
    return user, password


def login(http, user, password):
    response = http.post("/api/v1/auth/login", json={"username": user.username, "password": password})
    assert response.status_code == 200, response.text
    http.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return response


@pytest.mark.integration
def test_login_logout_cookie_and_server_revocation(anonymous_client):
    http, session = anonymous_client
    user, password = register(session)
    assert user.password_hash.startswith("$argon2id$") and password not in user.password_hash
    response = login(http, user, password)
    assert "HttpOnly" in response.headers["set-cookie"] and "SameSite=strict" in response.headers["set-cookie"]
    token = http.cookies.get("procureai_session")
    assert session.get(SessionRecord, digest(token))
    assert http.get("/api/v1/auth/me").json()["user"]["id"] == str(user.id)
    assert http.post("/api/v1/auth/logout").status_code == 200
    http.cookies.set("procureai_session", token)
    assert http.get("/api/v1/dashboard").status_code == 401


@pytest.mark.integration
@pytest.mark.parametrize("kind", ["expired", "revoked", "disabled"])
def test_invalid_sessions_rejected(anonymous_client, kind):
    http, session = anonymous_client
    user, password = register(session)
    login(http, user, password)
    record = session.get(SessionRecord, digest(http.cookies.get("procureai_session")))
    if kind == "expired":
        record.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    elif kind == "revoked":
        record.revoked = True
    else:
        user.active = False
    session.commit()
    assert http.get("/api/v1/dashboard").status_code == 401


@pytest.mark.integration
def test_password_errors_indistinguishable_and_bruteforce_persistent(anonymous_client):
    http, session = anonymous_client
    user, password = register(session)
    def attempt(username):
        return http.post("/api/v1/auth/login", json={"username": username, "password": "incorrect-password"})
    known, unknown = attempt(user.username), attempt("nonexistent")
    assert known.status_code == unknown.status_code == 401 and known.json() == unknown.json()
    for _ in range(get_settings().login_max_attempts - 1):
        assert attempt(user.username).status_code == 401
    assert attempt(user.username).status_code == 429
    assert http.post("/api/v1/auth/login", json={"username": user.username, "password": password}).status_code == 429


@pytest.mark.integration
@pytest.mark.parametrize("path", ["/dashboard", "/documents/A.txt", "/documents/some-id/metadata", "/documents/some-id/original", f"/evaluations/{uuid4()}", f"/analyses/{uuid4()}/report", f"/analyses/{uuid4()}/reviews", "/audit", "/admin/users"])
def test_direct_access_requires_authentication(anonymous_client, path):
    http, _ = anonymous_client
    assert http.get("/api/v1" + path).status_code == 401


@pytest.mark.integration
@pytest.mark.parametrize("role", ["ADMIN", "PROCUREMENT", "REVIEWER", "AUDITOR"])
def test_roles_enforced_on_direct_endpoints(anonymous_client, role):
    http, session = anonymous_client
    user, password = register(session, role)
    login(http, user, password)
    assert http.get("/api/v1/dashboard").status_code == 200
    assert http.get("/api/v1/admin/users").status_code == (200 if role == "ADMIN" else 403)
    configuration = http.get("/api/v1/admin/config")
    assert configuration.status_code == (200 if role == "ADMIN" else 403)
    assert "password" not in configuration.text and "database_url" not in configuration.text
    assert http.get("/api/v1/audit").status_code == (200 if role in ("ADMIN", "AUDITOR") else 403)
    response = http.post("/api/v1/demo/evaluations", json={"mode": "fixtures"})
    assert response.status_code == (201 if role in ("ADMIN", "PROCUREMENT") else 403)
    response = http.post(f"/api/v1/analyses/{uuid4()}/decisions", json={"expected_revision": 0, "state": "reviewed", "reason": "Revisión válida"})
    assert response.status_code == (404 if role in ("ADMIN", "REVIEWER") else 403)
    response = http.post("/api/v1/documents/upload", files={"file": ("A.txt", b"Potencia: 1200 kW COP", "text/plain")})
    assert response.status_code == (201 if role in ("ADMIN", "PROCUREMENT") else 403)


@pytest.mark.integration
def test_csrf_origin_and_user_management_revoke(anonymous_client):
    http, session = anonymous_client
    admin, password = register(session)
    bad_origin = http.post("/api/v1/auth/login", json={"username": admin.username, "password": password}, headers={"Origin": "https://evil.invalid"})
    assert bad_origin.status_code == 403
    login(http, admin, password)
    csrf = http.headers.pop("X-CSRF-Token")
    assert http.post("/api/v1/demo/evaluations", json={"mode": "fixtures"}).status_code == 403
    http.headers["X-CSRF-Token"] = csrf
    password2 = secrets.token_urlsafe(24)
    response = http.post("/api/v1/admin/users", json={"username": "managed-user", "password": password2, "role": "AUDITOR"})
    assert response.status_code == 201 and "password" not in response.text
    user = session.get(UserRecord, __import__("uuid").UUID(response.json()["id"]))
    from app.infrastructure.security import issue_session
    token, _ = issue_session(session, user, 600)
    session.commit()
    assert http.post(f"/api/v1/admin/users/{user.id}/revoke").status_code == 200
    assert session.get(SessionRecord, digest(token)).revoked


@pytest.mark.integration
def test_decision_identity_and_history_append_only(client, tmp_path):
    http, session = client
    from app.infrastructure.config import get_settings
    from app.infrastructure.storage import LocalDocumentStorage, get_storage
    from app.main import app
    app.dependency_overrides[get_storage] = lambda: LocalDocumentStorage(tmp_path)
    # Usar el flujo real con storage local configurado por las pruebas M4.
    from app.application.analyses import create_analysis, run_analysis
    from app.application.analysis_contracts import AnalysisRequest
    from app.application.documents import ingest_document
    settings = get_settings()
    storage = LocalDocumentStorage(tmp_path)
    document = ingest_document(session, storage, settings, "A.txt", b"Potencia: 1200 kW COP\nPrecio: USD 185000\nEntrega: 21 d\xc3\xadas", "text/plain")
    record = create_analysis(session, AnalysisRequest(request_id=uuid4(), provider="simulated", scenario="generator_demo_v1", documents=[{"document_id": document.id, "offer_id": "A"}]))
    run_analysis(session, record.id, settings, storage_factory=lambda *_: storage)
    user_id = http.get("/api/v1/auth/me").json()["user"]["id"]
    correlation = str(uuid4())
    response = http.post(f"/api/v1/analyses/{record.id}/decisions", headers={"X-Correlation-ID": correlation}, json={"expected_revision": 0, "state": "reviewed", "reason": "Comprobado con evidencia"})
    assert response.status_code == 200
    reviews = http.get(f"/api/v1/analyses/{record.id}/reviews").json()["items"]
    assert reviews[0]["user_id"] == user_id and reviews[0]["actor"] == "authenticated_user"
    events = list(session.scalars(select(AuditRecord).where(AuditRecord.correlation_id == correlation)))
    assert events and all(str(row.user_id) == user_id for row in events)
    for table in ("audit_events", "reviews", "analysis_versions", "evaluations"):
        for operation in (f"UPDATE {table} SET id=id", f"DELETE FROM {table}", f"TRUNCATE {table} CASCADE"):
            with pytest.raises(DBAPIError):
                with session.begin_nested():
                    session.execute(text(operation))
    assert len(http.get(f"/api/v1/analyses/{record.id}/reviews").json()["items"]) == 1


@pytest.mark.integration
def test_no_secrets_in_logs_and_validation(anonymous_client, caplog):
    http, session = anonymous_client
    user, password = register(session)
    with caplog.at_level(logging.INFO):
        login(http, user, password)
        token = http.cookies.get("procureai_session")
        http.get("/api/v1/dashboard?secret=" + password)
        response = http.post("/api/v1/auth/login", json={"username": "bad name", "password": password})
    assert response.status_code == 422 and password not in response.text
    assert password not in caplog.text and token not in caplog.text
    formatter = SafeJSONFormatter()
    record = logging.LogRecord("httpx", logging.ERROR, "", 1, "secret=" + password, (), None)
    assert password not in formatter.format(record)


def test_production_requires_secure_settings_and_headers():
    from pydantic import ValidationError
    from fastapi.testclient import TestClient
    from app.main import app
    with pytest.raises(ValidationError):
        Settings(environment="production")
    with pytest.raises(ValidationError):
        Settings(cors_origins=["*"])
    response = TestClient(app).get("/health/live", headers={"X-Correlation-ID": "bad\tsecret"})
    assert response.status_code == 200
    assert str(__import__("uuid").UUID(response.headers["X-Correlation-ID"]))
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.integration
def test_rate_limit_shared_counter(client, monkeypatch):
    http, _ = client
    monkeypatch.setattr(get_settings(), "rate_limit_per_minute", 10)
    for _ in range(10):
        assert http.get("/api/v1/dashboard").status_code == 200
    response = http.get("/api/v1/dashboard")
    assert response.status_code == 429 and response.headers["Retry-After"] == "60"


@pytest.mark.integration
def test_every_registered_business_endpoint_requires_authentication(anonymous_client):
    from app.main import app
    from fastapi.routing import APIRoute
    http, _ = anonymous_client
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api/") and route.path != "/api/v1/auth/login":
            path = route.path
            import re
            path = re.sub(r"\{[^}]+\}", str(uuid4()), path)
            for method in route.methods:
                response = http.request(method, path, json={})
                assert response.status_code == 401, (method, route.path, response.text)


@pytest.mark.integration
def test_ai_budget_rejects_before_any_remote_call(client, tmp_path):
    from app.application.analyses import create_analysis, run_analysis
    from app.application.analysis_contracts import AnalysisRequest
    from app.application.documents import ingest_document
    from app.infrastructure.storage import LocalDocumentStorage
    http, session = client
    settings = Settings(llm_max_calls_per_analysis=0)
    storage = LocalDocumentStorage(tmp_path)
    document = ingest_document(session, storage, settings, "A.txt", b"Potencia: 1200 kW COP", "text/plain")
    record = create_analysis(session, AnalysisRequest(request_id=uuid4(), provider="openai", scenario="generator_demo_v1", documents=[{"document_id": document.id, "offer_id": "A"}]))
    record = run_analysis(session, record.id, settings, storage_factory=lambda *_: storage)
    assert record.status == "failed" and record.error["code"] == "ai_budget_exceeded"
    assert record.metrics == []


@pytest.mark.integration
def test_procurement_reviewer_auditor_complete_flow(anonymous_client, tmp_path, monkeypatch):
    http, session = anonymous_client
    monkeypatch.setattr(get_settings(), "local_storage_path", tmp_path)
    procurement, pw = register(session, "PROCUREMENT")
    reviewer, reviewer_pw = register(session, "REVIEWER")
    auditor, auditor_pw = register(session, "AUDITOR")
    login(http, procurement, pw)
    documents = []
    from pathlib import Path
    for name in ("A", "B", "C", "A2"):
        data = (Path(__file__).resolve().parents[1] / "fixtures" / "pdf" / f"{name}.pdf").read_bytes()
        response = http.post("/api/v1/documents/upload", files={"file": (f"{name}.pdf", data, "application/pdf")})
        assert response.status_code == 201
        documents.append({"document_id": response.json()["id"], "offer_id": name})
    identifier = str(uuid4())
    assert http.post("/api/v1/analyses", json={"request_id": identifier, "provider": "simulated", "scenario": "generator_demo_v1", "documents": documents}).status_code == 201
    base = f"/api/v1/analyses/{identifier}"
    response = http.post(base + "/execute")
    assert response.status_code == 200 and response.json()["result"]["evaluation"]["ranking"] == ["A", "C"]
    payload = {"expected_revision": 0, "state": "reviewed", "reason": "Comprobación humana"}
    assert http.post(base + "/decisions", json=payload).status_code == 403
    login(http, reviewer, reviewer_pw)
    assert http.post(base + "/decisions", json=payload).status_code == 200
    payload.update(expected_revision=1, state="recommendation_approved")
    assert http.post(base + "/decisions", json=payload).status_code == 200
    login(http, auditor, auditor_pw)
    assert http.get(base + "/report").status_code == 200
    rows = http.get(base + "/reviews").json()["items"]
    assert len(rows) == 2 and all(row["user_id"] == str(reviewer.id) for row in rows)
    assert http.post(base + "/decisions", json=payload).status_code == 403
    assert http.get(f"/api/v1/documents/{documents[0]['document_id']}/original").content.startswith(b"%PDF-")
    http.cookies.clear()
    assert http.get(f"/api/v1/documents/{documents[0]['document_id']}/original").status_code == 401
