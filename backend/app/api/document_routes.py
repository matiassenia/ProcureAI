from urllib.parse import quote
from uuid import UUID
from datetime import datetime, timezone
import json
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.application.analyses import analysis_response, create_analysis, run_analysis
from app.application.analysis_contracts import AnalysisRequest, AnalysisResponse
from app.application.document_contracts import DocumentMetadata, TextPage
from app.application.documents import ingest_document, metadata, verified_original
from app.application.ports import DocumentStorage
from app.application.reporting import render_report
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_session
from app.infrastructure.models import AnalysisRecord, DocumentRecord, AnalysisVersionRecord
from app.application.reviews import latest_version
from app.infrastructure.storage import get_storage, make_storage
from app.api.audit_route import AuditedRoute
from app.application.jobs import enqueue, cancel
from app.infrastructure.models import JobRecord
from app.infrastructure.models import ReviewRecord, RequisitionRecord
from app.infrastructure.report_exports import pdf_report, excel_report

router = APIRouter(prefix="/api/v1", tags=["Documentos y análisis M3"], route_class=AuditedRoute)


@router.post("/documents/upload", response_model=DocumentMetadata, status_code=201)
def upload_document(file: UploadFile = File(...), session: Session = Depends(get_session),
                    storage: DocumentStorage = Depends(get_storage)):
    settings = get_settings()
    try:
        data = file.file.read(settings.max_document_bytes + 1)
        return ingest_document(session, storage, settings, file.filename, data, file.content_type)
    finally:
        file.file.close()


def uploaded_document(session: Session, document_id: str) -> DocumentRecord:
    record = session.get(DocumentRecord, document_id)
    if record is None or record.mode != "uploaded":
        raise HTTPException(404, "Documento cargado no encontrado.")
    return record


@router.get("/documents/{document_id}/metadata", response_model=DocumentMetadata)
def get_metadata(document_id: str, session: Session = Depends(get_session)):
    return metadata(uploaded_document(session, document_id))


@router.get("/documents/{document_id}/original")
def download_original(document_id: str, inline: bool = False, session: Session = Depends(get_session)):
    record = uploaded_document(session, document_id)
    data = verified_original(record, make_storage(get_settings(), record.storage_backend))
    return Response(content=data, media_type=record.content_type, headers={
        "Content-Disposition": ("inline" if inline else "attachment") + "; filename*=UTF-8''" + quote(record.original_name, safe=""),
        "X-Content-Type-Options": "nosniff",
    })


@router.post("/analyses", response_model=AnalysisResponse, status_code=201)
def new_analysis(payload: AnalysisRequest, session: Session = Depends(get_session)):
    return analysis_response(create_analysis(session, payload))


@router.post("/analyses/{run_id}/execute", response_model=AnalysisResponse)
def execute_analysis(run_id: UUID, session: Session = Depends(get_session)):
    if get_settings().async_processing:
        return analysis_response(enqueue(session, run_id))
    return analysis_response(run_analysis(session, run_id, get_settings()))


@router.get("/analyses/{run_id}/execution")
def execution_history(run_id: UUID, session: Session = Depends(get_session)):
    find_analysis(session, run_id)
    job = session.get(JobRecord, run_id)
    return {"status": job.status if job else "not_queued", "attempts": job.attempts if job else 0,
            "max_attempts": get_settings().worker_max_attempts, "history": job.history if job else []}


@router.get("/analyses/{run_id}/quality")
def document_quality(run_id: UUID, session: Session = Depends(get_session)):
    analysis = find_analysis(session, run_id)
    if analysis.status == "pending_human_review":
        return {"documents": analysis.result["documents"]}
    job = session.get(JobRecord, run_id)
    pages = job.checkpoint.get("pages", {}) if job else {}
    documents = []
    for selection in analysis.request["documents"]:
        document = metadata(uploaded_document(session, selection["document_id"]))
        if selection["document_id"] in pages:
            document = document.model_copy(update={"pages": [TextPage.model_validate(p) for p in pages[selection["document_id"]]]})
        documents.append(document)
    return {"documents": documents}


@router.post("/analyses/{run_id}/retry", response_model=AnalysisResponse)
def retry_analysis(run_id: UUID, session: Session = Depends(get_session)):
    return analysis_response(enqueue(session, run_id, retry=True, max_attempts=get_settings().worker_max_attempts))


@router.post("/analyses/{run_id}/cancel", response_model=AnalysisResponse)
def cancel_analysis(run_id: UUID, session: Session = Depends(get_session)):
    return analysis_response(cancel(session, run_id))


def find_analysis(session: Session, run_id: UUID) -> AnalysisRecord:
    record = session.get(AnalysisRecord, run_id)
    if record is None:
        raise HTTPException(404, "Análisis no encontrado.")
    return record


@router.get("/analyses/{run_id}", response_model=AnalysisResponse)
def analysis_status(run_id: UUID, session: Session = Depends(get_session)):
    return analysis_response(find_analysis(session, run_id))


@router.get("/analyses/{run_id}/report")
def get_report(run_id: UUID, download: bool = False, version: int | None = Query(None, ge=1),
               format: Literal["json", "txt", "pdf", "xlsx"] = "json", session: Session = Depends(get_session)):
    # Un lock compartido da coherencia entre versión, estado e historial durante exportación.
    record = session.scalar(select(AnalysisRecord).where(AnalysisRecord.id == run_id).with_for_update(read=True))
    if record is None:
        raise HTTPException(404, "Análisis no encontrado.")
    if record.status != "pending_human_review" or record.report is None:
        raise HTTPException(409, "El reporte no está disponible hasta finalizar el análisis.")
    current = latest_version(session, run_id)
    selected = version or current
    snapshot = session.get(AnalysisVersionRecord, (run_id, selected))
    if snapshot is None:
        raise HTTPException(404, "Versión no encontrada.")
    report = {**snapshot.report, "evaluation_version": selected, "is_current": selected == current,
              "current_review_state": record.review_state if selected == current else None,
              "current_review_revision": record.revision if selected == current else None}
    decisions = list(session.scalars(select(ReviewRecord).where(ReviewRecord.analysis_id == run_id,
                     ReviewRecord.evaluation_version <= selected).order_by(ReviewRecord.revision)))
    requisition = session.get(RequisitionRecord, record.requisition_id) if record.requisition_id else None
    context = {"run_id": str(run_id), "generated_at": datetime.now(timezone.utc).isoformat(),
               "requisition": f"{requisition.id} · {requisition.title}" if requisition else "Escenario ficticio generator_demo_v1 (sin requisición)",
               "review_state": record.review_state if selected == current else next((r.state for r in reversed(decisions) if r.evaluation_version == selected), "pending_review"),
               "decisions": [{"created_at": r.created_at.isoformat(), "evaluation_version": r.evaluation_version,
                   "revision": r.revision, "actor": str(r.user_id) if r.user_id else r.actor,
                   "kind": r.kind, "state": r.state, "reason": r.reason, "changes": r.changes} for r in decisions]}
    if format in ("pdf", "xlsx"):
        data = pdf_report(report, context) if format == "pdf" else excel_report(report, context)
        mime = "application/pdf" if format == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return Response(content=data, media_type=mime, headers={
            "Content-Disposition": f'attachment; filename="procureai-{record.id}-v{selected}.{format}"'})
    if not download and format == "json":
        return {"run_id": str(record.id), **report, "generation": context}
    text = f"Evaluación v{selected} · {'Actual' if selected == current else 'HISTÓRICA / OBSOLETA'}\n" + render_report(report)
    return Response(content=text, media_type="text/plain; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="procureai-{record.id}-v{selected}.txt"',
        "X-Content-Type-Options": "nosniff",
    })


@router.get("/analyses/{run_id}/export.json")
def download_report_json(run_id: UUID, version: int | None = Query(None, ge=1), session: Session = Depends(get_session)):
    report = get_report(run_id, download=False, version=version, format="json", session=session)
    return Response(json.dumps(report, ensure_ascii=False, indent=2), media_type="application/json", headers={
        "Content-Disposition": f'attachment; filename="procureai-{run_id}-v{report["evaluation_version"]}.json"'})


@router.get("/analyses/{run_id}/drafts")
def get_drafts(run_id: UUID, version: int | None = Query(None, ge=1), download: bool = False, session: Session = Depends(get_session)):
    record = find_analysis(session, run_id)
    if record.status != "pending_human_review":
        raise HTTPException(409, "Las consultas todavía no están disponibles.")
    current = latest_version(session, run_id)
    selected = version or current
    snapshot = session.get(AnalysisVersionRecord, (run_id, selected))
    if snapshot is None:
        raise HTTPException(404, "Versión no encontrada.")
    if download:
        text = f"Evaluación v{selected} · {'Actual' if selected == current else 'HISTÓRICA / OBSOLETA'}\n\n"
        text += "\n\n".join(item["subject"] + "\n" + item["body"] for item in snapshot.drafts)
        return Response(content=text, media_type="text/plain; charset=utf-8", headers={
            "Content-Disposition": f'attachment; filename="consultas-{run_id}-v{selected}.txt"'})
    return {"run_id": str(record.id), "status": "draft_not_sent", "evaluation_version": selected,
            "is_current": selected == current, "drafts": snapshot.drafts}
