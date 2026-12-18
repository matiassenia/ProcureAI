import json
from time import perf_counter
from uuid import uuid4
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.application.assistant import AssistantQuery, Principal, ProcurementQueries, converse
from app.application.documents import verified_original
from app.application.quality import export_csv
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_session
from app.infrastructure.models import DocumentRecord
from app.infrastructure.storage import make_storage
from app.infrastructure.observability import LangfuseMetadataObserver
from app.api.audit_route import AuditedRoute

def private_response(response: Response):
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/api/v1/ai", tags=["M7 · Asistente y calidad"], dependencies=[Depends(private_response)], route_class=AuditedRoute)


def authenticated_principal(request: Request) -> Principal:
    """Identidad M5: organización única, mismos recursos de lectura que las rutas históricas."""
    user = getattr(request.state, "user", None)
    if user is None:
        raise HTTPException(401, "Autenticación requerida.")
    return Principal(subject=str(user.id), role=user.role, organization_access=True)


def administrator(principal: Principal = Depends(authenticated_principal)):
    if principal.role != "ADMIN":
        raise HTTPException(403, "Se requiere rol administrador.")
    return principal


@router.get("/status")
def status(principal: Principal = Depends(authenticated_principal)):
    settings = get_settings()
    return {"subject": principal.subject, "role": principal.role, "mode": "deterministic_read_only",
        "openai_configured": bool(settings.openai_api_key and settings.openai_api_key.get_secret_value().strip()),
        "model": settings.openai_model, "langfuse_enabled": settings.langfuse_enabled,
        "scope": "single_organization", "analysis_ids": principal.analysis_ids, "requisition_ids": principal.requisition_ids}


@router.post("/assistant")
def assistant(query: AssistantQuery, principal: Principal = Depends(authenticated_principal), session: Session = Depends(get_session)):
    trace_id = str(uuid4())
    observer = LangfuseMetadataObserver(get_settings())
    start = perf_counter()
    observer.record(trace_id, {"node": "assistant", "event": "started"})
    try:
        result = converse(query, ProcurementQueries(session, principal))
    except HTTPException as exc:
        observer.record(trace_id, {"node": "assistant", "event": "failed", "error_code": f"http_{exc.status_code}"})
        raise
    observer.record(trace_id, {"node": "assistant", "event": "completed", "real_calls": 0,
                              "latency_ms": round((perf_counter() - start) * 1000, 3)})
    return result


@router.get("/sources/{analysis_id}/versions/{version}")
def evaluation_source(analysis_id: UUID, version: int, principal: Principal = Depends(authenticated_principal), session: Session = Depends(get_session)):
    row = ProcurementQueries(session, principal).snapshot(analysis_id, version)
    return {"evaluation_version": row.version, "result": row.result, "report": row.report}


@router.get("/sources/{analysis_id}/versions/{version}/documents/{document_id}")
def document_source(analysis_id: UUID, version: int, document_id: str,
                    principal: Principal = Depends(authenticated_principal), session: Session = Depends(get_session)):
    row = ProcurementQueries(session, principal).snapshot(analysis_id, version)
    if document_id not in {offer["document_id"] for offer in row.result["offers"]}:
        raise HTTPException(403, "El documento no pertenece a la evaluación autorizada.")
    doc = session.get(DocumentRecord, document_id)
    if doc is None:
        raise HTTPException(404, "Documento no encontrado.")
    data = verified_original(doc, make_storage(get_settings(), doc.storage_backend))
    return Response(data, media_type=doc.content_type, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/quality")
def quality_runs(principal: Principal = Depends(administrator)):
    path = get_settings().quality_results_path
    items = []
    if path.is_dir():
        for file in sorted(path.glob("*.json"))[-100:]:
            try:
                UUID(file.stem)
                result = json.loads(file.read_text(encoding="utf-8"))
                items.append({k: result[k] for k in ("id", "dataset_version", "model", "provider", "simulated", "prompt_version", "summary")})
            except (ValueError, KeyError):
                continue
    return {"items": items}


@router.get("/quality/{run_id}")
def quality_run(run_id: UUID, format: str = "json", principal: Principal = Depends(administrator)):
    path = get_settings().quality_results_path / f"{run_id}.json"
    if not path.is_file():
        raise HTTPException(404, "Resultado de evaluación no encontrado.")
    result = json.loads(path.read_text(encoding="utf-8"))
    if format == "csv":
        return Response(export_csv(result), media_type="text/csv", headers={"Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="{run_id}.csv"'})
    return result
