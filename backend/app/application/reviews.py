from datetime import datetime, timezone
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application.analysis_contracts import AnalysisResult
from app.application.document_contracts import TextPage
from app.application.errors import ProcessingError
from app.application.evidence import validate_candidate
from app.application.reporting import build_drafts, build_report
from app.domain.evaluation import FIELD_LABELS, evaluate
from app.domain.models import Offer
from app.infrastructure.models import AnalysisRecord, AnalysisVersionRecord, DocumentRecord, ReviewRecord


def latest_version(session: Session, run_id):
    return session.scalar(select(func.max(AnalysisVersionRecord.version)).where(AnalysisVersionRecord.analysis_id == run_id)) or 0


def save_version(session: Session, record: AnalysisRecord):
    version = latest_version(session, record.id) + 1
    report = {**record.report, "evaluation_version": version, "created_at_revision": record.revision}
    record.report = report
    session.add(AnalysisVersionRecord(analysis_id=record.id, version=version, id=uuid4(),
        result=record.result, report=report, drafts=record.drafts))
    session.flush()
    return version


def lock_review(session: Session, run_id, expected_revision):
    record = session.scalar(select(AnalysisRecord).where(AnalysisRecord.id == run_id).with_for_update().execution_options(populate_existing=True))
    if record is None:
        raise ProcessingError("analysis_not_found", "Análisis no encontrado.")
    if record.status != "pending_human_review":
        raise ProcessingError("review_conflict", "Solo se revisan análisis completados.")
    if record.revision != expected_revision:
        raise ProcessingError("review_conflict", "Otra revisión guardó cambios. Recargue la versión actual antes de continuar.")
    return record


def correct_field(session: Session, run_id, payload, *, user_id=None):
    record = lock_review(session, run_id, payload.expected_revision)
    result = AnalysisResult.model_validate(record.result)
    offer = next((item for item in result.offers if item.id == payload.offer_id), None)
    if offer is None:
        raise ProcessingError("offer_not_found", "Oferta no encontrada.")
    if payload.origin == "confirmed":
        doc = session.get(DocumentRecord, offer.document_id)
        candidates = dict.fromkeys(FIELD_LABELS)
        candidates[payload.field] = payload.evidence.model_dump()
        validated = validate_candidate(candidates, offer.document_id, offer.id, offer.document_sha256,
                                       [TextPage.model_validate(page) for page in doc.pages])
        field = getattr(validated, payload.field).model_dump(mode="json")
        field["origin"] = "confirmed"
    else:
        value = payload.value
        if value is not None and payload.field in ("delivery_days", "warranty_months"):
            if not value.isascii() or not value.isdigit():
                raise ProcessingError("invalid_correction", "El plazo y la garantía deben ser enteros.")
            value = int(value)
        field = None if value is None else {"value": value, "source": None, "origin": "manual"}
    updated = offer.model_dump(mode="json")
    previous = updated[payload.field]
    updated[payload.field] = field
    try:
        corrected = Offer.model_validate(updated)
    except ValidationError as exc:
        raise ProcessingError("invalid_correction", "El valor no cumple el contrato del campo.") from exc
    offers = [corrected if item.id == offer.id else item for item in result.offers]
    new_result = result.model_copy(update={"offers": offers, "evaluation": evaluate(offers, result.requirement, result.exchange_rates)})
    original = session.get(AnalysisVersionRecord, (run_id, 1)).result
    original_offer = next(item for item in original["offers"] if item["id"] == offer.id)
    record.revision += 1
    record.review_state = "pending_review"
    record.updated_at = datetime.now(timezone.utc)
    record.result = new_result.model_dump(mode="json")
    record.report = build_report(new_result)
    record.drafts = [item.model_dump(mode="json") for item in build_drafts(new_result)]
    version = save_version(session, record)
    session.add(ReviewRecord(id=uuid4(), analysis_id=run_id, revision=record.revision,
        user_id=user_id, actor="authenticated_user" if user_id else "development_environment",
        evaluation_version=version, kind="correction", state=record.review_state, reason=payload.reason,
        changes={"offer_id": offer.id, "field": payload.field, "original": original_offer[payload.field],
                 "previous": previous, "corrected": corrected.model_dump(mode="json")[payload.field]}))
    session.commit()
    return record


def decide(session: Session, run_id, payload, *, user_id=None):
    record = lock_review(session, run_id, payload.expected_revision)
    if payload.state == "recommendation_approved":
        if not record.result["evaluation"]["recommended_offer_id"]:
            raise ProcessingError("review_conflict", "No existe recomendación que aprobar.")
        if record.review_state != "reviewed":
            raise ProcessingError("review_conflict", "Marque la evaluación como revisada antes de aprobar.")
    record.revision += 1
    record.review_state = payload.state
    record.updated_at = datetime.now(timezone.utc)
    session.add(ReviewRecord(id=uuid4(), analysis_id=run_id, revision=record.revision,
        user_id=user_id, actor="authenticated_user" if user_id else "development_environment",
        evaluation_version=latest_version(session, run_id), kind="decision", state=payload.state,
        reason=payload.reason, changes={"recommended_offer_id": record.result["evaluation"]["recommended_offer_id"]}))
    session.commit()
    return record
