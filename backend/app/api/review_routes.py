from decimal import Decimal, localcontext
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application.analyses import analysis_response
from app.application.review_contracts import RequisitionInput, CorrectionInput, DecisionInput, ReviewState
from app.application.reviews import correct_field, decide, latest_version
from app.domain.models import Requirement, Reference
from app.infrastructure.database import get_session
from app.infrastructure.models import RequisitionRecord, AnalysisRecord, AnalysisVersionRecord, ReviewRecord, DocumentRecord
from app.api.audit_route import AuditedRoute

router = APIRouter(prefix="/api/v1", tags=["Requisiciones y revisión humana M4"], route_class=AuditedRoute)


def serialize(record):
    return {column.name: getattr(record, column.name) for column in record.__table__.columns}


def page(session, statement, offset, limit):
    total = session.scalar(select(func.count()).select_from(statement.subquery()))
    return {"items": [serialize(item) for item in session.scalars(statement.offset(offset).limit(limit))],
            "total": total, "offset": offset, "limit": limit}


@router.post("/requisitions", status_code=201)
def create_requisition(payload: RequisitionInput, session: Session = Depends(get_session)):
    identifier = uuid4()
    quote = f"Requisito manual: mínimo {payload.minimum_power} {payload.unit} {payload.rating}."
    requirement = Requirement(minimum_power=payload.minimum_power, unit=payload.unit, rating=payload.rating,
        source=Reference(document_id=f"requisition:{identifier}", page=1, quote=quote, origin="manual_requirement"))
    record = RequisitionRecord(id=identifier, title=payload.title, description=payload.description,
        technical_requirement=requirement.model_dump(mode="json"), comparison_currency=payload.comparison_currency)
    session.add(record)
    session.commit()
    return serialize(record)


@router.get("/requisitions")
def requisitions(q: str = Query("", max_length=200), status: str | None = Query(None, pattern="^open$"),
                 offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100), session: Session = Depends(get_session)):
    statement = select(RequisitionRecord).order_by(RequisitionRecord.created_at.desc(), RequisitionRecord.id)
    if q:
        statement = statement.where(RequisitionRecord.title.icontains(q, autoescape=True))
    if status:
        statement = statement.where(RequisitionRecord.status == status)
    return page(session, statement, offset, limit)


@router.get("/requisitions/{identifier}")
def requisition(identifier: UUID, session: Session = Depends(get_session)):
    record = session.get(RequisitionRecord, identifier)
    if record is None:
        raise HTTPException(404, "Requisición no encontrada.")
    return serialize(record)


@router.get("/analyses")
def analyses(status: str | None = Query(None, pattern="^(queued|running|failed|pending_human_review)$"),
             review_state: ReviewState | None = None, requisition_id: UUID | None = None,
             offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100), session: Session = Depends(get_session)):
    statement = select(AnalysisRecord).order_by(AnalysisRecord.created_at.desc(), AnalysisRecord.id)
    if status:
        statement = statement.where(AnalysisRecord.status == status)
    if review_state:
        statement = statement.where(AnalysisRecord.review_state == review_state)
    if requisition_id:
        statement = statement.where(AnalysisRecord.requisition_id == requisition_id)
    # Listado liviano: los snapshots se consultan en el detalle.
    total = session.scalar(select(func.count()).select_from(statement.subquery()))
    return {"total": total, "offset": offset, "limit": limit, "items": [{
        "id": item.id, "created_at": item.created_at, "status": item.status,
        "review_state": item.review_state, "revision": item.revision, "requisition_id": item.requisition_id,
        "provider": item.request["provider"],
    } for item in session.scalars(statement.offset(offset).limit(limit))]}


@router.get("/dashboard")
def dashboard(session: Session = Depends(get_session)):
    counts = dict(session.execute(select(AnalysisRecord.status, func.count()).group_by(AnalysisRecord.status)).all())
    states = dict(session.execute(select(AnalysisRecord.review_state, func.count()).where(
        AnalysisRecord.status == "pending_human_review").group_by(AnalysisRecord.review_state)).all())
    return {"requisitions": session.scalar(select(func.count()).select_from(RequisitionRecord)),
            "documents": session.scalar(select(func.count()).select_from(DocumentRecord).where(DocumentRecord.mode == "uploaded")),
            "analyses": sum(counts.values()), "processing": counts.get("queued", 0) + counts.get("running", 0),
            "failed": counts.get("failed", 0), "pending_review": states.get("pending_review", 0),
            "approved": states.get("recommendation_approved", 0)}


@router.post("/analyses/{run_id}/corrections")
def correction(run_id: UUID, payload: CorrectionInput, request: Request, session: Session = Depends(get_session)):
    return analysis_response(correct_field(session, run_id, payload, user_id=request.state.user.id))


@router.post("/analyses/{run_id}/decisions")
def decision(run_id: UUID, payload: DecisionInput, request: Request, session: Session = Depends(get_session)):
    return analysis_response(decide(session, run_id, payload, user_id=request.state.user.id))


@router.get("/analyses/{run_id}/reviews")
def history(run_id: UUID, offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100), session: Session = Depends(get_session)):
    if session.get(AnalysisRecord, run_id) is None:
        raise HTTPException(404, "Análisis no encontrado.")
    return page(session, select(ReviewRecord).where(ReviewRecord.analysis_id == run_id).order_by(ReviewRecord.revision.desc()), offset, limit)


@router.get("/analyses/{run_id}/versions")
def versions(run_id: UUID, offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100), session: Session = Depends(get_session)):
    if session.get(AnalysisRecord, run_id) is None:
        raise HTTPException(404, "Análisis no encontrado.")
    statement = select(AnalysisVersionRecord).where(AnalysisVersionRecord.analysis_id == run_id).order_by(AnalysisVersionRecord.version.desc())
    total = latest_version(session, run_id)
    return {"total": total, "offset": offset, "limit": limit, "items": [{
        "id": row.id, "version": row.version, "created_at": row.created_at, "is_current": row.version == total,
    } for row in session.scalars(statement.offset(offset).limit(limit))]}


@router.get("/analyses/{run_id}/versions/{version}")
def version_detail(run_id: UUID, version: int, session: Session = Depends(get_session)):
    row = session.get(AnalysisVersionRecord, (run_id, version))
    if row is None:
        raise HTTPException(404, "Versión no encontrada.")
    return {**serialize(row), "is_current": version == latest_version(session, run_id)}


@router.get("/analyses/{run_id}/comparison")
def comparison(run_id: UUID, session: Session = Depends(get_session)):
    row = session.get(AnalysisRecord, run_id)
    if row is None:
        raise HTTPException(404, "Análisis no encontrado.")
    if row.status != "pending_human_review":
        raise HTTPException(409, "El análisis todavía no tiene comparación.")
    evaluation = row.result["evaluation"]
    winner = next((item for item in evaluation["results"] if item["offer_id"] == evaluation["recommended_offer_id"]), None)
    with localcontext() as context:
        context.prec = 50
        differences = {
            item["offer_id"]: str(Decimal(item["normalized_price_usd"]) - Decimal(winner["normalized_price_usd"]))
            if winner and item["normalized_price_usd"] is not None else None for item in evaluation["results"]}
    return {"evaluation_version": latest_version(session, run_id), "differences": differences}
