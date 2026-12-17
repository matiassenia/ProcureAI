"""Comprueba 0001→head→0001→head conservando datos anteriores en una base aislada."""
import os
from hashlib import sha256
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.infrastructure.config import get_settings


def verify():
    url = os.environ["MIGRATION_TEST_DATABASE_URL"]
    if not (make_url(url).database or "").endswith("_migration_test"):
        raise ValueError("Use exclusivamente una base desechable terminada en _migration_test")
    os.environ["DATABASE_URL"] = url
    get_settings.cache_clear()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    engine = create_engine(url)
    with engine.connect() as connection:
        revision = MigrationContext.configure(connection).get_current_revision()
    if revision is None:
        command.upgrade(config, "0001")
    elif revision not in ("0001", "0002", "0003"):
        raise ValueError("Versión de esquema inesperada en la base de migraciones")
    if revision == "0003":
        command.downgrade(config, "0002")
    command.upgrade(config, "0002")
    with engine.begin() as connection:
        connection.execute(text("""INSERT INTO analyses (id, status, request, events, metrics, result, report, drafts)
            VALUES ('a97d3210-d5f9-42ca-8bf3-69e900000003', 'pending_human_review', '{}', '[]', '[]',
                    CAST(:result AS jsonb), CAST(:report AS jsonb), '[]') ON CONFLICT (id) DO NOTHING"""),
            {"result": '{"migration_test":true}', "report": '{"legacy_report":true}'})
    for action in ("upgrade", "downgrade", "upgrade"):
        if action == "upgrade":
            command.upgrade(config, "head")
            command.check(config)
            with engine.connect() as connection:
                assert connection.execute(text("SELECT result FROM analysis_versions WHERE analysis_id = 'a97d3210-d5f9-42ca-8bf3-69e900000003' AND version = 1")).scalar_one() == {"migration_test": True}
        else:
            command.downgrade(config, "0002")
        with engine.connect() as connection:
            assert connection.execute(text("SELECT result FROM analyses WHERE id = 'a97d3210-d5f9-42ca-8bf3-69e900000003'")).scalar_one() == {"migration_test": True}
    content = "Documento ficticio anterior a M3"
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO documents (id, sha256, content, mode) VALUES (:id, :hash, :content, 'fixtures') "
            "ON CONFLICT (id) DO NOTHING"
        ), {"id": "migration-legacy", "hash": sha256(content.encode()).hexdigest(), "content": content})
        connection.execute(text(
            "INSERT INTO evaluations (id, snapshot) VALUES ('a97d3210-d5f9-42ca-8bf3-69e900000001', "
            "CAST(:snapshot AS jsonb)) ON CONFLICT (id) DO NOTHING"
        ), {"snapshot": '{"mode":"fixtures","migration_test":true}'})
    for action in ("upgrade", "downgrade", "upgrade"):
        if action == "upgrade":
            command.upgrade(config, "head")
            command.check(config)
        else:
            command.downgrade(config, "0001")
        with engine.connect() as connection:
            assert connection.execute(text(
                "SELECT content FROM documents WHERE id = 'migration-legacy'"
            )).scalar_one() == content
            assert connection.execute(text(
                "SELECT snapshot FROM evaluations WHERE id = 'a97d3210-d5f9-42ca-8bf3-69e900000001'"
            )).scalar_one() == {"mode": "fixtures", "migration_test": True}
    engine.dispose()
    print("Migraciones verificadas: 0001 -> 0003 -> 0001 -> 0003; documento y evaluación anteriores conservados.")
    print("También 0002 -> 0003 -> 0002 -> 0003: resultado M3 conservado y versionado sin reextracción.")


if __name__ == "__main__":
    verify()
