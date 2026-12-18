import logging
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.schemas import DemoRequest, DocumentResponse, EvaluationSnapshot
from app.api.document_routes import router as document_router
from app.api.review_routes import router as review_router
from app.api.ai_routes import router as ai_router
from app.api.upload_limit import UploadLimitMiddleware
from app.application.errors import ProcessingError
from app.application.demo import run_demo
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_session
from app.infrastructure.models import DocumentRecord, EvaluationRecord
from app.api.security import authorize
from app.api.auth_routes import router as auth_router
from app.api.audit_route import AuditedRoute
from app.infrastructure.http_observability import SecurityObservabilityMiddleware, configure_telemetry

logger = logging.getLogger(__name__)
configure_telemetry(get_settings())
app = FastAPI(title="ProcureAI", version="0.8.0", dependencies=[Depends(authorize)], description="Procura autenticada de una sola organización; revisión humana obligatoria.")
app.router.route_class = AuditedRoute
app.add_middleware(UploadLimitMiddleware, max_bytes=get_settings().max_document_bytes + 65536)
app.add_middleware(
    CORSMiddleware, allow_origins=get_settings().cors_origins,
    allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-CSRF-Token", "X-Correlation-ID"],
)
app.add_middleware(SecurityObservabilityMiddleware)
app.include_router(auth_router)
app.include_router(document_router)
app.include_router(review_router)
app.include_router(ai_router)


@app.get("/api/v1/demo/case")
def delivery_case(session: Session = Depends(get_session)):
    if not get_settings().demo_delivery_enabled:
        return {"enabled": False}
    from app.application.delivery import CASE_ID, RUN_ID
    from app.infrastructure.models import AnalysisRecord
    record = session.get(AnalysisRecord, RUN_ID)
    return {"enabled": True, "requisition_id": str(CASE_ID), "analysis_id": str(RUN_ID),
            "status": record.status if record else "not_prepared"}


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Solicitud inválida; revise formato y límites."})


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
    logger.error("database_unavailable")
    return JSONResponse(status_code=503, content={"detail": "Base de datos no disponible o sin migrar."})


@app.get("/health/live")
def live():
    return {"status": "ok"}


@app.get("/health/ready")
def ready(session: Session = Depends(get_session)):
    version = session.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    if version != "0005":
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
