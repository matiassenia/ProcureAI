"""Backup consistente y restauración exclusivamente en bases nuevas *_restore_test."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

import psycopg
from psycopg import sql
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.application.documents import verified_original
from app.infrastructure.config import get_settings
from app.infrastructure.models import DocumentRecord
from app.infrastructure.storage import make_storage


def digest_file(path):
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pg_command(executable, url, *args):
    parsed = make_url(url)
    env = {**os.environ, "PGPASSWORD": parsed.password or ""}
    subprocess.run([executable, "--host", parsed.host or "127.0.0.1", "--port", str(parsed.port or 5432),
                    "--username", parsed.username or "", "--dbname", parsed.database, *args],
                   env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=300)


def fingerprints(connection):
    result = {}
    for table in sorted(inspect(connection).get_table_names(schema="public")):
        # Nombres obtenidos del catálogo, siempre quoted por el dialecto.
        quoted = connection.dialect.identifier_preparer.quote(table)
        rows = connection.execute(text(f"SELECT to_jsonb(t)::text FROM {quoted} AS t")).scalars()
        hashes = sorted(sha256(row.encode()).hexdigest() for row in rows)
        result[table] = {"rows": len(hashes), "sha256": sha256("\n".join(hashes).encode()).hexdigest()}
    return result


def backup(destination: Path, settings):
    if not destination.parent.is_dir():
        raise ValueError("El directorio padre de backup debe existir.")
    destination.mkdir(exist_ok=False)
    originals = destination / "originals"
    originals.mkdir()
    engine = create_engine(settings.database_url, isolation_level="REPEATABLE READ")
    try:
        with engine.connect() as connection, connection.begin():
            snapshot = connection.scalar(text("SELECT pg_export_snapshot()"))
            pg_command("pg_dump", settings.database_url, "--format=custom", "--no-owner", "--no-acl",
                       f"--snapshot={snapshot}", f"--file={destination / 'database.dump'}")
            tables = fingerprints(connection)
            documents = []
            with Session(bind=connection) as session:
                for index, doc in enumerate(session.query(DocumentRecord).filter_by(mode="uploaded").order_by(DocumentRecord.id)):
                    data = verified_original(doc, make_storage(settings, doc.storage_backend))
                    relative = f"originals/{index:08d}.bin"
                    (destination / relative).write_bytes(data)
                    documents.append({"id": doc.id, "sha256": doc.sha256, "size_bytes": doc.size_bytes,
                                      "storage_key": doc.storage_key, "file": relative})
            manifest = {"format": "procureai-backup-v1", "created_at": datetime.now(timezone.utc).isoformat(),
                        "tables": tables, "documents": documents,
                        "files": {"database.dump": digest_file(destination / "database.dump"),
                                  **{d["file"]: d["sha256"] for d in documents}}}
            (destination / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            verify_archive(destination)
            return manifest
    finally:
        engine.dispose()


def verify_archive(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["format"] != "procureai-backup-v1":
        raise ValueError("Formato de backup no admitido.")
    root = directory.resolve()
    for relative, expected in manifest["files"].items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or digest_file(path) != expected:
            raise ValueError("Hash de backup inválido.")
    for doc in manifest["documents"]:
        if doc["file"] not in manifest["files"] or manifest["files"][doc["file"]] != doc["sha256"]:
            raise ValueError("Manifiesto documental inconsistente.")
        if (root / doc["file"]).stat().st_size != doc["size_bytes"]:
            raise ValueError("Tamaño documental inconsistente.")
    return manifest


def restore(directory: Path, target_url: str, storage: Path):
    target = make_url(target_url)
    if not target.database or not target.database.endswith("_restore_test") or target.database in ("postgres", "template0", "template1"):
        raise ValueError("Restauración permitida solo a una base nueva *_restore_test.")
    if storage.exists() or not storage.parent.is_dir():
        raise ValueError("El almacenamiento destino debe ser nuevo y tener padre existente.")
    manifest = verify_archive(directory)
    admin = target.set(database="postgres", drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(admin, autocommit=True) as connection:
        # CREATE DATABASE falla si existe: jamás DROP, TRUNCATE ni --clean.
        connection.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(target.database)))
    storage.mkdir(exist_ok=False)
    pg_command("pg_restore", target_url, "--no-owner", "--no-acl", "--exit-on-error", str(directory / "database.dump"))
    engine = create_engine(target_url)
    try:
        with engine.connect() as connection:
            if fingerprints(connection) != manifest["tables"]:
                raise ValueError("La restauración no coincide con los registros del backup.")
        with Session(engine) as session:
            records = session.query(DocumentRecord).filter_by(mode="uploaded").all()
            by_id = {d["id"]: d for d in manifest["documents"]}
            if {r.id for r in records} != set(by_id):
                raise ValueError("Registros y originales no corresponden.")
            for record in records:
                original = by_id[record.id]
                if record.sha256 != original["sha256"] or record.size_bytes != original["size_bytes"]:
                    raise ValueError("Metadatos documentales inconsistentes.")
                # Reubicar originales locales/S3 a storage local aislado conservando identidad/hash.
                key = sha256(record.id.encode()).hexdigest()[:32]
                (storage / key).write_bytes((directory / original["file"]).read_bytes())
                record.storage_backend, record.storage_key = "local", key
            session.commit()
            settings = get_settings().model_copy(update={"local_storage_path": storage})
            for record in records:
                verified_original(record, make_storage(settings, "local"))
        result = {"status": "verified", "tables": manifest["tables"], "documents": len(records),
                  "storage_relocated": "local", "database": target.database}
        (storage / "restore-verification.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description="Backup/restauración aislada de ProcureAI")
    parser.add_argument("operation", choices=["backup", "verify", "restore"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--storage", type=Path)
    arguments = parser.parse_args()
    if arguments.operation == "backup":
        result = backup(arguments.directory, get_settings())
    elif arguments.operation == "verify":
        result = verify_archive(arguments.directory)
    else:
        if arguments.storage is None:
            parser.error("restore requiere --storage")
        result = restore(arguments.directory, os.environ["RESTORE_DATABASE_URL"], arguments.storage)
    print(json.dumps({"status": "verified", "documents": len(result["documents"]) if isinstance(result["documents"], list) else result["documents"]}))


if __name__ == "__main__":
    main()
