from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.application.analyses import analysis_response, create_analysis, run_analysis
from app.application.analysis_contracts import AnalysisRequest, AnalysisResponse
from app.application.document_contracts import DocumentMetadata
from app.application.documents import ingest_document, metadata, verified_original
from app.application.ports import DocumentStorage
from app.application.reporting import render_report
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_session
from app.infrastructure.models import AnalysisRecord, DocumentRecord
from app.infrastructure.storage import get_storage, make_storage

router = APIRouter(prefix="/api/v1", tags=["Documentos y análisis M3"])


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
def download_original(document_id: str, session: Session = Depends(get_session)):
    record = uploaded_document(session, document_id)
    data = verified_original(record, make_storage(get_settings(), record.storage_backend))
    return Response(content=data, media_type=record.content_type, headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(record.original_name, safe=""),
        "X-Content-Type-Options": "nosniff",
    })


@router.post("/analyses", response_model=AnalysisResponse, status_code=201)
def new_analysis(payload: AnalysisRequest, session: Session = Depends(get_session)):
    return analysis_response(create_analysis(session, payload))


@router.post("/analyses/{run_id}/execute", response_model=AnalysisResponse)
def execute_analysis(run_id: UUID, session: Session = Depends(get_session)):
    return analysis_response(run_analysis(session, run_id, get_settings()))


def find_analysis(session: Session, run_id: UUID) -> AnalysisRecord:
    record = session.get(AnalysisRecord, run_id)
    if record is None:
        raise HTTPException(404, "Análisis no encontrado.")
    return record


@router.get("/analyses/{run_id}", response_model=AnalysisResponse)
def analysis_status(run_id: UUID, session: Session = Depends(get_session)):
    return analysis_response(find_analysis(session, run_id))


@router.get("/analyses/{run_id}/report")
def get_report(run_id: UUID, download: bool = False, session: Session = Depends(get_session)):
    record = find_analysis(session, run_id)
    if record.status != "pending_human_review" or record.report is None:
        raise HTTPException(409, "El reporte no está disponible hasta finalizar el análisis.")
    if not download:
        return {"run_id": str(record.id), **record.report}
    return Response(content=render_report(record.report), media_type="text/plain; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="procureai-{record.id}.txt"',
        "X-Content-Type-Options": "nosniff",
    })


@router.get("/analyses/{run_id}/drafts")
def get_drafts(run_id: UUID, session: Session = Depends(get_session)):
    record = find_analysis(session, run_id)
    if record.status != "pending_human_review":
        raise HTTPException(409, "Las consultas todavía no están disponibles.")
    return {"run_id": str(record.id), "status": "draft_not_sent", "drafts": record.drafts}
