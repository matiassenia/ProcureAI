from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4

from sqlalchemy.orm import Session

from app.application.document_contracts import DocumentMetadata, TextPage
from app.application.errors import ProcessingError
from app.application.ports import DocumentStorage
from app.infrastructure.config import Settings
from app.infrastructure.models import DocumentRecord
from app.infrastructure.text_extraction import validate_upload


def metadata(record: DocumentRecord) -> DocumentMetadata:
    return DocumentMetadata(
        id=record.id, original_name=record.original_name, sha256=record.sha256,
        size_bytes=record.size_bytes, content_type=record.content_type,
        storage_backend=record.storage_backend, text_status=record.text_status,
        pages=[TextPage.model_validate(page) for page in record.pages or []], error_code=record.error_code,
    )


def ingest_document(session: Session, storage: DocumentStorage, settings: Settings,
                    name: str, data: bytes, content_type: str | None, *, commit: bool = True) -> DocumentMetadata:
    mime = validate_upload(name, data, settings.max_document_bytes, content_type)
    key = uuid4().hex
    storage.put(key, data, mime)
    record = DocumentRecord(
        id=key, sha256=sha256(data).hexdigest(), content="", mode="uploaded",
        original_name=name, content_type=mime, size_bytes=len(data), storage_backend=storage.backend,
        storage_key=key, text_status="uploaded", pages=[], received_at=datetime.now(timezone.utc),
    )
    try:
        session.add(record)
        session.commit() if commit else session.flush()
    except Exception:
        session.rollback()
        storage.delete(key)
        raise
    return metadata(record)


def verified_original(record: DocumentRecord, storage: DocumentStorage) -> bytes:
    data = storage.get(record.storage_key)
    if len(data) != record.size_bytes or sha256(data).hexdigest() != record.sha256:
        raise ProcessingError("document_integrity", "El original no coincide con el hash y tamaño registrados.")
    return data
