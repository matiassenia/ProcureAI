from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class DocumentRecord(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    content: Mapped[str] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(String(20))
    original_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    storage_backend: Mapped[str | None] = mapped_column(String(20), nullable=True)
    storage_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    text_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    pages: Mapped[list[dict] | None] = mapped_column(JSONB, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EvaluationRecord(Base):
    __tablename__ = "evaluations"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)


class EvaluationDocumentRecord(Base):
    __tablename__ = "evaluation_documents"

    evaluation_id: Mapped[UUID] = mapped_column(ForeignKey("evaluations.id"), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), primary_key=True)
    duplicate_of: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)


class AnalysisRecord(Base):
    __tablename__ = "analyses"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[str] = mapped_column(String(40), index=True)
    current_node: Mapped[str | None] = mapped_column(String(60), nullable=True)
    request: Mapped[dict] = mapped_column(JSONB)
    events: Mapped[list[dict]] = mapped_column(JSONB)
    metrics: Mapped[list[dict]] = mapped_column(JSONB)
    result: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    report: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    drafts: Mapped[list[dict]] = mapped_column(JSONB)
    error: Mapped[dict | None] = mapped_column(JSONB, nullable=True)


class AnalysisDocumentRecord(Base):
    __tablename__ = "analysis_documents"

    analysis_id: Mapped[UUID] = mapped_column(ForeignKey("analyses.id"), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), primary_key=True)
    offer_id: Mapped[str] = mapped_column(String(80))
    duplicate_of: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
