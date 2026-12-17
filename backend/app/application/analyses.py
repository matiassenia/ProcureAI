from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.application.analysis_contracts import AnalysisRequest, AnalysisResponse, AnalysisResult
from app.application.documents import metadata, verified_original
from app.application.errors import ProcessingError
from app.application.evidence import validate_candidate
from app.application.extraction import extract_with_retries
from app.application.fixtures import load_fixtures
from app.application.reporting import build_drafts, build_report
from app.application.workflow import execute_workflow
from app.domain.evaluation import detect_duplicates, evaluate, normalize_price
from app.domain.models import Currency, Requirement
from app.infrastructure.config import Settings
from app.infrastructure.llm import make_llm_provider
from app.infrastructure.models import AnalysisDocumentRecord, AnalysisRecord, DocumentRecord, RequisitionRecord
from app.application.reviews import save_version
from app.infrastructure.observability import LangfuseMetadataObserver
from app.infrastructure.storage import make_storage
from app.infrastructure.text_extraction import extract_text, validate_upload


def analysis_response(record: AnalysisRecord) -> AnalysisResponse:
    return AnalysisResponse(
        id=record.id, created_at=record.created_at, updated_at=record.updated_at,
        status=record.status, current_node=record.current_node, provider=record.request["provider"],
        events=record.events, metrics=record.metrics, result=record.result if record.status == "pending_human_review" else None,
        drafts=record.drafts if record.status == "pending_human_review" else [], error=record.error,
        revision=record.revision, review_state=record.review_state, requisition_id=record.requisition_id,
    )


def create_analysis(session: Session, request: AnalysisRequest) -> AnalysisRecord:
    payload = request.model_dump(mode="json")
    if request.requisition_id and session.get(RequisitionRecord, request.requisition_id) is None:
        raise ProcessingError("requisition_not_found", "Requisición no encontrada.")
    existing = session.get(AnalysisRecord, request.request_id)
    if existing:
        if AnalysisRequest.model_validate(existing.request).model_dump(mode="json") != payload:
            raise ProcessingError("idempotency_conflict", "El UUID ya corresponde a otra solicitud.")
        return existing
    for selection in request.documents:
        doc = session.get(DocumentRecord, selection.document_id)
        if doc is None or doc.mode != "uploaded":
            raise ProcessingError("document_not_found", "Seleccione documentos cargados, no fixtures históricos.")
    # El INSERT con conflicto protege también solicitudes concurrentes con el mismo UUID.
    session.execute(insert(AnalysisRecord).values(
        id=request.request_id, status="queued", request=payload, events=[], metrics=[], drafts=[], requisition_id=request.requisition_id,
    ).on_conflict_do_nothing(index_elements=["id"]))
    session.flush()
    record = session.get(AnalysisRecord, request.request_id, populate_existing=True)
    if record.request != payload:
        raise ProcessingError("idempotency_conflict", "El UUID ya corresponde a otra solicitud.")
    for selection in request.documents:
        session.execute(insert(AnalysisDocumentRecord).values(
            analysis_id=request.request_id, document_id=selection.document_id, offer_id=selection.offer_id,
        ).on_conflict_do_nothing())
    session.commit()
    return record


def run_analysis(session: Session, run_id: UUID, settings: Settings, *, provider=None, storage_factory=make_storage) -> AnalysisRecord:
    record = session.get(AnalysisRecord, run_id)
    if record is None:
        raise ProcessingError("analysis_not_found", "Análisis no encontrado.")
    if record.status in ("pending_human_review", "failed"):
        return record
    claimed = session.execute(update(AnalysisRecord).where(
        AnalysisRecord.id == run_id, AnalysisRecord.status == "queued",
    ).values(status="running", updated_at=datetime.now(timezone.utc)).returning(AnalysisRecord.id)).scalar_one_or_none()
    session.commit()
    if claimed is None:
        raise ProcessingError("analysis_running", "El análisis ya está en ejecución.")
    session.refresh(record)
    request = AnalysisRequest.model_validate(record.request)
    scenario = load_fixtures()
    requirement = scenario.requirement
    if request.requisition_id:
        requisition = session.get(RequisitionRecord, request.requisition_id)
        requirement = Requirement.model_validate(requisition.technical_requirement)
    # Las tasas ficticias del escenario nunca se aplican implícitamente a compras creadas por el usuario.
    exchange_rates = [] if request.requisition_id else scenario.exchange_rates
    observer = LangfuseMetadataObserver(settings)

    def save():
        record.updated_at = datetime.now(timezone.utc)
        session.commit()

    def progress(node: str, event: str):
        record.current_node = node
        record.events = [*record.events, {"node": node, "event": event, "at": datetime.now(timezone.utc).isoformat()}]
        save()

    def metric(item: dict):
        record.metrics = [*record.metrics, item]
        save()
        observer.record(str(run_id), item)

    def failed(error: dict):
        session.rollback()
        session.refresh(record)
        record.status = "failed"
        record.error = error
        record.result = None
        record.report = None
        record.drafts = []
        record.events = [*record.events, {"node": error["node"], "event": "failed", "at": error["at"], "code": error["code"]}]
        save()

    def ingestion(state):
        docs = []
        for selection in request.documents:
            doc = session.get(DocumentRecord, selection.document_id)
            if doc is None or doc.mode != "uploaded":
                raise ProcessingError("document_not_found", "El original ya no está disponible.")
            storage = storage_factory(settings, doc.storage_backend)
            data = verified_original(doc, storage)
            validate_upload(doc.original_name, data, settings.max_document_bytes, doc.content_type)
            docs.append((selection, doc, data))
        return {"documents": docs}

    def text_extraction(state):
        pages = {}
        for selection, doc, data in state["documents"]:
            try:
                extracted = extract_text(data, doc.content_type,
                                         max_pages=settings.max_document_pages, max_chars=settings.max_document_chars)
            except ProcessingError as exc:
                doc.text_status = "failed"
                doc.error_code = exc.code
                doc.content = ""
                doc.pages = []
                save()
                raise
            doc.pages = [page.model_dump(mode="json") for page in extracted]
            doc.content = "\n\n".join(page.text for page in extracted)
            doc.text_status = "processed"
            doc.error_code = None
            pages[selection.document_id] = extracted
            save()
        return {"pages": pages}

    def structured_extraction(state):
        selected_provider = provider or make_llm_provider(request.provider, settings)
        candidates = {}
        for selection in request.documents:
            candidates[selection.document_id] = extract_with_retries(
                selected_provider, state["pages"][selection.document_id], run_id=str(run_id),
                document_id=selection.document_id, max_retries=settings.llm_max_retries, record=metric,
                input_price=settings.llm_input_usd_per_million, output_price=settings.llm_output_usd_per_million,
            )
        return {"candidates": candidates}

    def validate(state):
        return {"offers": [validate_candidate(
            state["candidates"][selection.document_id], selection.document_id, selection.offer_id,
            doc.sha256, state["pages"][selection.document_id],
        ) for selection, doc, _ in state["documents"]]}

    def normalize(state):
        rates = {rate.currency: rate.usd_per_unit for rate in exchange_rates}
        rates[Currency.USD] = Decimal("1")
        return {"normalized_prices": {offer.id: normalize_price(offer, rates) for offer in state["offers"]}}

    def technical(state):
        evaluation = evaluate(state["offers"], requirement, exchange_rates)
        # Los nodos previos y evaluate utilizan los mismos helpers determinísticos.
        for item in evaluation.results:
            if item.duplicate_of != state["duplicates"].get(item.offer_id) or item.normalized_price_usd != state["normalized_prices"][item.offer_id]:
                raise ProcessingError("rules_inconsistent", "Los pasos determinísticos no coinciden.")
        return {"evaluation": evaluation}

    def register(state):
        result = AnalysisResult(
            mode=request.provider, requirement=requirement, exchange_rates=exchange_rates,
            documents=[metadata(doc) for _, doc, _ in state["documents"]],
            offers=state["offers"], evaluation=state["evaluation"],
        )
        source = scenario.documents[-1]
        session.execute(insert(DocumentRecord).values(
            id=source.id, sha256=source.sha256, content=source.content, mode="fixtures",
        ).on_conflict_do_nothing(index_elements=["id"]))
        existing_source = session.get(DocumentRecord, source.id)
        if existing_source.sha256 != source.sha256:
            raise ProcessingError("scenario_changed", "El escenario requiere un identificador versionado.")
        by_offer = {offer.id: offer.document_id for offer in state["offers"]}
        for offer_id, canonical_id in state["duplicates"].items():
            link = session.get(AnalysisDocumentRecord, (run_id, by_offer[offer_id]))
            link.duplicate_of = by_offer[canonical_id]
        record.result = result.model_dump(mode="json")
        save()
        return {"result": result}

    def report(state):
        record.report = build_report(state["result"])
        save()
        return {"report": record.report}

    def drafts(state):
        generated = build_drafts(state["result"])
        record.drafts = [draft.model_dump(mode="json") for draft in generated]
        save()
        return {"drafts": generated}

    def pending(state):
        record.status = "pending_human_review"
        save_version(session, record)
        save()

    execute_workflow({
        "ingestion": ingestion, "text_extraction": text_extraction,
        "structured_extraction": structured_extraction, "schema_evidence_validation": validate,
        "duplicate_detection": lambda state: {"duplicates": detect_duplicates(state["offers"])},
        "currency_normalization": normalize, "technical_evaluation": technical,
        "register_results": register, "generate_report": report, "generate_drafts": drafts,
        "pending_human_review": pending,
    }, progress, failed)
    return record
