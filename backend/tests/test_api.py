from fastapi.testclient import TestClient
from fastapi import FastAPI, File, UploadFile
from sqlalchemy.exc import OperationalError
import pytest

from app.infrastructure.config import get_settings
from app.infrastructure.database import get_session
from app.main import app
from app.api.upload_limit import UploadLimitMiddleware
from app.api.security import authorize


def test_liveness_does_not_require_database():
    with TestClient(app) as client:
        assert client.get("/health/live").json() == {"status": "ok"}


def test_demo_requires_explicit_fixture_mode():
    app.dependency_overrides[authorize] = lambda: None
    with TestClient(app) as client:
        for payload in ({}, {"mode": "llm"}, {"mode": "fixtures", "send_email": True}):
            assert client.post("/api/v1/demo/evaluations", json=payload).status_code == 422
    app.dependency_overrides.clear()


def test_fixture_mode_can_be_disabled():
    settings = get_settings()
    original = settings.demo_fixtures_enabled
    settings.demo_fixtures_enabled = False
    app.dependency_overrides[authorize] = lambda: None
    try:
        with TestClient(app) as client:
            response = client.post("/api/v1/demo/evaluations", json={"mode": "fixtures"})
            assert response.status_code == 403
    finally:
        app.dependency_overrides.clear()
        settings.demo_fixtures_enabled = original


def test_database_errors_are_opaque():
    def broken_session():
        raise OperationalError("secret-host-password", {}, Exception("secret-password"))
        yield  # pragma: no cover

    app.dependency_overrides[get_session] = broken_session
    try:
        with TestClient(app) as client:
            response = client.get("/health/ready")
            assert response.status_code == 503
            assert "secret" not in response.text
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("chunked", [False, True])
def test_multipart_request_limit_also_applies_without_content_length(chunked):
    limited = FastAPI()
    limited.add_middleware(UploadLimitMiddleware, max_bytes=512)

    @limited.post("/api/v1/documents/upload")
    async def receive_file(file: UploadFile = File(...)):
        return {"bytes": len(await file.read())}

    data = (b'--test-boundary\r\nContent-Disposition: form-data; name="file"; filename="A.txt"\r\n'
            b'Content-Type: text/plain\r\n\r\n' + b"x" * 1024
            + b"\r\n--test-boundary--\r\n")
    content = (part for part in (data[:1000], data[1000:])) if chunked else data
    with TestClient(limited) as client:
        response = client.post("/api/v1/documents/upload", content=content,
                               headers={"Content-Type": "multipart/form-data; boundary=test-boundary"})
    assert response.status_code == 413
