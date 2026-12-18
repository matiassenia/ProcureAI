from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from app.application.document_contracts import DocumentMetadata
from app.domain.models import Evaluation, ExchangeRate, Model, Offer, Requirement


class AnalysisDocument(Model):
    document_id: str = Field(min_length=1, max_length=120)
    offer_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")


class AnalysisRequest(Model):
    request_id: UUID = Field(default_factory=uuid4)
    provider: Literal["simulated", "openai"]
    scenario: Literal["generator_demo_v1"]
    documents: list[AnalysisDocument] = Field(min_length=1, max_length=10)
    requisition_id: UUID | None = None

    @model_validator(mode="after")
    def unique_documents_and_labels(self):
        if len({doc.document_id for doc in self.documents}) != len(self.documents):
            raise ValueError("Cada documento solo puede aparecer una vez")
        if len({doc.offer_id for doc in self.documents}) != len(self.documents):
            raise ValueError("Cada oferta necesita una etiqueta única")
        return self


class AnalysisResult(Model):
    mode: Literal["simulated", "openai"]
    requirement: Requirement
    exchange_rates: list[ExchangeRate]
    documents: list[DocumentMetadata]
    offers: list[Offer]
    evaluation: Evaluation


class DraftQuery(Model):
    offer_id: str
    document_id: str
    subject: str
    body: str
    status: Literal["draft_not_sent"] = "draft_not_sent"


class AnalysisResponse(Model):
    id: UUID
    created_at: datetime
    updated_at: datetime
    status: Literal["queued", "running", "pending_human_review", "failed", "cancelled"]
    current_node: str | None
    provider: Literal["simulated", "openai"]
    events: list[dict]
    metrics: list[dict]
    result: AnalysisResult | None
    drafts: list[DraftQuery]
    error: dict | None
    human_review_required: Literal[True] = True
    revision: int = 0
    review_state: str = "pending_review"
    requisition_id: UUID | None = None
