"""Pruebas operativas reales en bases nuevas; jamás restauran sobre la demo."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import monotonic, sleep
from uuid import uuid4

import psycopg
from psycopg import sql
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.backup import backup, restore, verify_archive
from app.application.analyses import create_analysis, run_analysis
from app.application.analysis_contracts import AnalysisRequest
from app.application.demo import run_demo
from app.application.documents import ingest_document
from app.application.jobs import enqueue
from app.application.reviews import decide
from app.application.review_contracts import DecisionInput
from app.infrastructure.config import Settings
from app.infrastructure.models import AnalysisRecord, AnalysisVersionRecord, JobRecord
from app.infrastructure.security import audit, create_user
from app.infrastructure.storage import LocalDocumentStorage


@pytest.fixture
def operational_database(tmp_path):
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requiere TEST_DATABASE_URL y PostgreSQL local de pruebas")
    parsed = make_url(url)
    assert parsed.database.endswith("_test")
    target = parsed.set(database=f"procureai_m6_{uuid4().hex[:12]}_test")
    with psycopg.connect(parsed.set(database="postgres", drivername="postgresql").render_as_string(hide_password=False), autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target.database)))
    target_url = target.render_as_string(hide_password=False)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                   env={**os.environ, "DATABASE_URL": target_url}, check=True, capture_output=True)
    settings = Settings(_env_file=None, database_url=target_url, local_storage_path=tmp_path / "source")
    engine = create_engine(target_url)
    yield engine, settings
    engine.dispose()
    # Se conserva únicamente la base nueva de esta prueba para inspección; no hay DROP.


def seed_analysis(engine, settings, *, count=1):
    with Session(engine) as session:
        documents = []
        for label in ("A", "C")[:count]:
            data = (Path("fixtures/pdf") / f"{label}.pdf").read_bytes()
            doc = ingest_document(session, LocalDocumentStorage(settings.local_storage_path), settings, label + ".pdf", data, "application/pdf")
            documents.append({"document_id": doc.id, "offer_id": label})
        record = create_analysis(session, AnalysisRequest(provider="simulated", scenario="generator_demo_v1", documents=documents))
        return record.id


@pytest.mark.integration
def test_worker_process_killed_recovers_checkpoint_once(operational_database):
    engine, settings = operational_database
    run_id = seed_analysis(engine, settings, count=2)
    with Session(engine) as session:
        enqueue(session, run_id)
    # Proveedor simulado real; interrumpir la segunda llamada tras persistir el primer candidato.
    code = """
import time
from app.worker import process_one
from app.application.analyses import run_analysis
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_engine
from app.infrastructure.llm import SimulatedLLMProvider
class Interrupted(SimulatedLLMProvider):
    calls = 0
    def extract(self, pages):
        self.calls += 1
        if self.calls == 2:
            time.sleep(120)
        return super().extract(pages)
def runner(session, run_id, settings, **kwargs):
    return run_analysis(session, run_id, settings, provider=Interrupted(), **kwargs)
process_one(get_engine(), get_settings(), runner=runner)
"""
    process = subprocess.Popen([sys.executable, "-c", code], env={**os.environ, "DATABASE_URL": settings.database_url,
        "LOCAL_STORAGE_PATH": str(settings.local_storage_path)}, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        deadline = monotonic() + 30
        while monotonic() < deadline:
            with Session(engine) as session:
                job = session.get(JobRecord, run_id)
                analysis = session.get(AnalysisRecord, run_id)
                if job and len(job.checkpoint.get("candidates", {})) == 1 and len(analysis.metrics) == 2:
                    break
            if process.poll() is not None:
                pytest.fail("El proceso worker terminó antes del checkpoint: " + process.stderr.read().decode())
            sleep(.1)
        else:
            pytest.fail("No se alcanzó el checkpoint durable")
    finally:
        process.kill()
        process.wait(timeout=10)
    with Session(engine) as session:
        job = session.get(JobRecord, run_id)
        job.lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
        session.commit()
    from app.worker import process_one
    assert process_one(engine, settings)
    with Session(engine) as session:
        analysis = session.get(AnalysisRecord, run_id)
        assert analysis.status == "pending_human_review"
        assert analysis.result["evaluation"]["ranking"] == ["A", "C"]
        assert len(analysis.metrics) == 3  # éxito A, intento C interrumpido, éxito C recuperado.
        assert sum(item["outcome"] == "started" for item in analysis.metrics) == 1
        assert session.get(JobRecord, run_id).attempts == 2
        assert session.query(AnalysisVersionRecord).filter_by(analysis_id=run_id).count() == 1
    assert not process_one(engine, settings)


@pytest.mark.integration
def test_complete_backup_restore_and_document_hashes(operational_database, tmp_path):
    if not shutil.which("pg_dump") or not shutil.which("pg_restore"):
        pytest.skip("Clientes PostgreSQL requeridos; disponible en imagen verification")
    engine, settings = operational_database
    run_id = seed_analysis(engine, settings)
    import secrets
    with Session(engine) as session:
        user = create_user(session, "restore-reviewer", secrets.token_urlsafe(24), "REVIEWER")
        session.commit()
        user_id = user.id
        session.info["user_id"] = user.id
        run_demo(session)
        run_analysis(session, run_id, settings)
        decide(session, run_id, DecisionInput(expected_revision=0, state="reviewed", reason="Decisión a recuperar"), user_id=user_id)
        audit(session, "restore.probe", str(run_id))
        session.commit()
    destination = tmp_path / "backup"
    manifest = backup(destination, settings)
    for name in ("users", "reviews", "audit_events", "evaluations", "analysis_versions"):
        assert manifest["tables"][name]["rows"] > 0
    target = make_url(settings.database_url).set(database=f"procureai_{uuid4().hex[:12]}_restore_test").render_as_string(hide_password=False)
    restored = restore(destination, target, tmp_path / "restored-originals")
    assert restored["status"] == "verified" and restored["documents"] == 1
    # Un segundo restore no puede sobrescribir base ni originales existentes.
    with pytest.raises((ValueError, psycopg.errors.DuplicateDatabase)):
        restore(destination, target, tmp_path / "other-originals")
    with Session(engine) as session:
        assert session.get(AnalysisRecord, run_id).review_state == "reviewed"
    original = destination / manifest["documents"][0]["file"]
    original.write_bytes(b"alterado")
    with pytest.raises(ValueError, match="Hash"):
        verify_archive(destination)


@pytest.mark.parametrize("database", ["procureai", "procureai_test", "postgres", "production"])
def test_restore_rejects_existing_environment_names(tmp_path, database):
    with pytest.raises(ValueError, match="base nueva"):
        restore(tmp_path, f"postgresql+psycopg://local@127.0.0.1/{database}", tmp_path / "storage")
