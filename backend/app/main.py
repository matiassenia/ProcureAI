import logging
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.schemas import DemoRequest, DocumentResponse, EvaluationSnapshot
from app.api.document_routes import router as document_router
from app.api.review_routes import router as review_router
from app.api.upload_limit import UploadLimitMiddleware
from app.application.errors import ProcessingError
from app.application.demo import run_demo
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_session
from app.infrastructure.models import DocumentRecord, EvaluationRecord

logger = logging.getLogger(__name__)
app = FastAPI(title="ProcureAI", version="0.2.0", description="Documentos, extracción explícita simulada/OpenAI y fixtures; revisión humana obligatoria.")
app.add_middleware(UploadLimitMiddleware, max_bytes=get_settings().max_document_bytes + 65536)
app.add_middleware(
    CORSMiddleware, allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
)
app.include_router(document_router)
app.include_router(review_router)


@app.exception_handler(ProcessingError)
async def processing_error(request: Request, exc: ProcessingError):
    status = 422
    if exc.code in ("document_not_found", "analysis_not_found", "requisition_not_found", "offer_not_found"):
        status = 404
    elif exc.code in ("idempotency_conflict", "analysis_running", "review_conflict"):
        status = 409
    elif exc.code == "document_too_large":
        status = 413
    elif exc.code == "storage_unavailable":
        status = 503
    return JSONResponse(status_code=status, content={"detail": exc.message, "code": exc.code})


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    logger.error("Error de persistencia en %s (%s)", request.url.path, type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "Base de datos no disponible o sin migrar."})


@app.get("/health/live")
def live():
    return {"status": "ok"}


@app.get("/health/ready")
def ready(session: Session = Depends(get_session)):
    version = session.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    if version != "0003":
        raise HTTPException(503, "La versión del esquema no coincide con la aplicación.")
    return {"status": "ready", "schema_revision": version}


@app.post("/api/v1/demo/evaluations", response_model=EvaluationSnapshot, status_code=201)
def create_demo(payload: DemoRequest, session: Session = Depends(get_session)):
    if not get_settings().demo_fixtures_enabled:
        raise HTTPException(403, "El modo fixtures está deshabilitado.")
    return run_demo(session)


@app.get("/api/v1/evaluations/{evaluation_id}", response_model=EvaluationSnapshot)
def get_evaluation(evaluation_id: UUID, session: Session = Depends(get_session)):
    record = session.get(EvaluationRecord, evaluation_id)
    if record is None:
        raise HTTPException(404, "Evaluación no encontrada.")
    return record.snapshot


@app.get("/api/v1/documents/{document_id}", response_model=DocumentResponse)
def get_document(document_id: str, session: Session = Depends(get_session)):
    record = session.get(DocumentRecord, document_id)
    if record is None or record.mode != "fixtures":
        raise HTTPException(404, "Documento no encontrado.")
    return DocumentResponse(id=record.id, sha256=record.sha256, content=record.content, mode=record.mode)
