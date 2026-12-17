import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.infrastructure.database import get_session
from app.main import app


@pytest.fixture
def client():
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
                assert session.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0003"
                with TestClient(app) as test_client:
                    yield test_client, session
            finally:
                app.dependency_overrides.clear()
                transaction.rollback()
    engine.dispose()
