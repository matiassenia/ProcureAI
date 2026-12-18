import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.infrastructure.database import get_session
from app.main import app
from app.infrastructure.security import create_user
from app.infrastructure.config import get_settings


@pytest.fixture(autouse=True)
def synchronous_regression(monkeypatch):
    monkeypatch.setattr(get_settings(), "async_processing", False)


@pytest.fixture
def anonymous_client():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Defina TEST_DATABASE_URL para una base de pruebas migrada")
    if not (make_url(url).database or "").endswith("_test"):
        pytest.fail("La base de integración debe terminar en _test")
    engine = create_engine(url)
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            app.dependency_overrides[get_session] = lambda: session
            try:
                assert session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0005"
                with TestClient(app) as test_client:
                    yield test_client, session
            finally:
                app.dependency_overrides.clear()
                transaction.rollback()
    engine.dispose()


@pytest.fixture
def client(anonymous_client):
    client, session = anonymous_client
    import secrets
    password = secrets.token_urlsafe(24)
    create_user(session, "regression-admin", password, "ADMIN")
    session.commit()
    response = client.post("/api/v1/auth/login", json={"username": "regression-admin", "password": password})
    assert response.status_code == 200
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    yield client, session
