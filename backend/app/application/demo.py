from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.application.contracts import EvaluationSnapshot
from app.application.fixtures import load_fixtures
from app.domain.evaluation import evaluate
from app.infrastructure.models import DocumentRecord, EvaluationDocumentRecord, EvaluationRecord


def run_demo(session: Session) -> EvaluationSnapshot:
    scenario = load_fixtures()
    evaluation = evaluate(scenario.offers, scenario.requirement, scenario.exchange_rates)
    snapshot = EvaluationSnapshot(
        id=uuid4(), created_at=datetime.now(timezone.utc), requirement=scenario.requirement,
        exchange_rates=scenario.exchange_rates, offers=scenario.offers, evaluation=evaluation,
    )
    duplicates = {
        offer.document_id: next(
            other.document_id for other in scenario.offers if other.id == result.duplicate_of
        )
        for result in evaluation.results if result.duplicate_of
        for offer in scenario.offers if offer.id == result.offer_id
    }
    for document in scenario.documents:
        session.execute(insert(DocumentRecord).values(
            id=document.id, sha256=document.sha256, content=document.content, mode="fixtures",
        ).on_conflict_do_nothing(index_elements=["id"]))
        existing = session.get(DocumentRecord, document.id)
        if existing.sha256 != document.sha256 or existing.content != document.content:
            raise ValueError("El documento fixture cambió; use un ID versionado para conservar historial")
    session.add(EvaluationRecord(
        id=snapshot.id, created_at=snapshot.created_at, snapshot=snapshot.model_dump(mode="json"),
    ))
    session.flush()
    session.add_all([
        EvaluationDocumentRecord(
            evaluation_id=snapshot.id, document_id=document.id,
            duplicate_of=duplicates.get(document.id),
        ) for document in scenario.documents
    ])
    session.commit()
    return snapshot
