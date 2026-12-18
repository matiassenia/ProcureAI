"""Asistente extractivo de solo lectura: el texto nunca define herramientas ni código."""
import re
from decimal import localcontext
from typing import Annotated, Literal, TypedDict
from uuid import UUID

from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from pydantic import Field, StringConstraints
from sqlalchemy import select

from app.application.analysis_contracts import AnalysisResult
from app.application.reviews import latest_version
from app.domain.evaluation import evaluate
from app.domain.models import Model
from app.infrastructure.models import AnalysisVersionRecord, RequisitionRecord, ReviewRecord

Topic = Literal["auto", "requisition", "offers", "eligibility", "comparison", "missing", "evidence", "decisions", "history", "queries"]


class Principal(Model):
    subject: str = Field(min_length=1, max_length=80)
    role: Literal["PROCUREMENT", "REVIEWER", "ADMIN", "AUDITOR"]
    organization_access: bool = False
    analysis_ids: list[UUID] = []
    requisition_ids: list[UUID] = []

    def authorize(self, resource: str, identifier: UUID):
        from fastapi import HTTPException
        allowed = self.analysis_ids if resource == "analysis" else self.requisition_ids
        if not self.organization_access and identifier not in allowed:
            raise HTTPException(403, "No tiene acceso a este recurso.")


class AssistantQuery(Model):
    question: str = Field(min_length=1, max_length=2000)
    analysis_id: UUID | None = None
    requisition_id: UUID | None = None
    version: int | None = Field(default=None, ge=1)
    topic: Topic = "auto"


class Source(Model):
    kind: Literal["evaluation", "document", "requisition", "reviews"]
    identifier: str
    evaluation_version: int | None = None
    page: int | None = None
    quote: Annotated[str, StringConstraints(strip_whitespace=False)] | None = None


class ToolResult(Model):
    topic: str
    answer: str
    data: dict | list | None = None
    sources: list[Source] = []
    evaluation_version: int | None = None
    insufficient_information: bool = False


class AssistantState(TypedDict, total=False):
    topic: str
    result: ToolResult


def classify(query: AssistantQuery):
    if query.topic != "auto":
        return query.topic
    text = query.question.casefold()
    # Solo selecciona una operación permitida; la pregunta no se interpola en SQL ni prompts.
    patterns = [("decisions", r"decisi|aprob|rechaz"), ("history", r"histori|version"),
        ("evidence", r"evidencia|cita|document"), ("missing", r"falt|ausen"),
        ("queries", r"consulta|aclaraci"), ("comparison", r"precio|barat|monetari|compar|costo"),
        ("eligibility", r"elegib|técnic|tecnic|cumpl|potencia"),
        ("requisition", r"requisici|requerim"), ("offers", r"oferta|proveedor")]
    return next((topic for topic, pattern in patterns if re.search(pattern, text)), "unknown")


class ProcurementQueries:
    """Servicios autorizados; todas las consultas tienen parámetros y ámbitos del servidor."""

    def __init__(self, session, principal: Principal):
        self.session, self.principal = session, principal

    def snapshot(self, identifier: UUID, version: int | None):
        from fastapi import HTTPException
        self.principal.authorize("analysis", identifier)
        selected = version or latest_version(self.session, identifier)
        row = self.session.get(AnalysisVersionRecord, (identifier, selected))
        if row is None:
            raise HTTPException(404, "Evaluación versionada no encontrada.")
        return row

    def execute(self, query: AssistantQuery, topic: str) -> ToolResult:
        from fastapi import HTTPException
        if topic == "requisition" and query.requisition_id:
            self.principal.authorize("requisition", query.requisition_id)
            row = self.session.get(RequisitionRecord, query.requisition_id)
            if row is None:
                raise HTTPException(404, "Requisición no encontrada.")
            return ToolResult(topic=topic, answer="Requisición aportada manualmente; todavía no implica una evaluación.",
                data={"title": row.title, "description": row.description, "requirement": row.technical_requirement,
                      "status": row.status, "comparison_currency": row.comparison_currency},
                sources=[Source(kind="requisition", identifier=str(row.id))])
        if topic == "unknown" or query.analysis_id is None:
            return ToolResult(topic=topic, answer="No hay información suficiente. Seleccione una evaluación o requisición y una consulta de lectura admitida.", insufficient_information=True)
        row = self.snapshot(query.analysis_id, query.version)
        result = AnalysisResult.model_validate(row.result)
        version = row.version
        sources = [Source(kind="evaluation", identifier=str(query.analysis_id), evaluation_version=version)]
        # Reutiliza reglas puras; no confía en cálculos o conversiones de un modelo.
        evaluation = evaluate(result.offers, result.requirement, result.exchange_rates)
        data = None
        answer = "Datos de la evaluación seleccionada. No constituye una adjudicación."
        insufficient = False
        if topic == "requisition":
            data = result.requirement.model_dump(mode="json")
            answer = "Requisito utilizado en esta versión de evaluación."
        elif topic == "offers":
            data = [offer.model_dump(mode="json") for offer in result.offers]
            answer = "Ofertas registradas. No se infiere la identidad de proveedores ausentes del esquema."
        elif topic in ("eligibility", "comparison", "missing"):
            data = evaluation.model_dump(mode="json")
            answer = {"eligibility": "Elegibilidad calculada por el motor determinístico; no se equiparan kW/kVA ni COP/PRP.",
                "comparison": "Comparación monetaria con las tasas explícitas de esta versión; importes decimales, sin tasas de mercado inferidas.",
                "missing": "Hallazgos y datos faltantes de cada oferta; los datos ausentes no se completan por suposición."}[topic]
            if topic == "comparison":
                winner = next((item for item in evaluation.results if item.offer_id == evaluation.recommended_offer_id), None)
                with localcontext() as context:
                    context.prec = 50
                    data["differences_usd"] = {item.offer_id: str(item.normalized_price_usd - winner.normalized_price_usd)
                        if winner and item.normalized_price_usd is not None else None for item in evaluation.results}
                if winner:
                    answer += f" Primera oferta comparable: {winner.offer_id}, USD {winner.normalized_price_usd}. Pendiente de revisión humana."
                else:
                    insufficient = True
                    answer += " No existe información suficiente para recomendar una oferta comparable."
            elif topic == "missing":
                data = [{"offer_id": item.offer_id, "missing_fields": item.missing_fields, "reasons": item.reasons} for item in evaluation.results]
            elif topic == "eligibility":
                data = [{"offer_id": item.offer_id, "technical_status": item.technical_status, "reasons": item.reasons} for item in evaluation.results]
        elif topic == "evidence":
            references = []
            for offer in result.offers:
                for field in ("power", "unit", "rating", "price", "currency", "delivery_days", "warranty_months"):
                    claim = getattr(offer, field)
                    if claim and claim.source and claim.source.origin == "document":
                        source = claim.source
                        references.append({"offer_id": offer.id, "field": field, "value": str(claim.value),
                            "document_id": source.document_id, "page": source.page, "quote": source.quote})
                        sources.append(Source(kind="document", identifier=source.document_id, evaluation_version=version,
                                              page=source.page, quote=source.quote))
            data = references
            insufficient = not references
            answer = "Citas documentales de esta versión." if references else "Esta versión no contiene evidencia documental suficiente."
        elif topic == "queries":
            data = row.drafts
            answer = "Consultas borrador de esta evaluación; no se han enviado."
        elif topic in ("history", "decisions"):
            # Segunda autorización por herramienta y permiso específico para decisiones humanas.
            self.principal.authorize("analysis", query.analysis_id)
            if topic == "decisions" and self.principal.role not in ("REVIEWER", "ADMIN", "AUDITOR"):
                raise HTTPException(403, "El rol no permite consultar decisiones humanas.")
            if topic == "history":
                rows = self.session.scalars(select(AnalysisVersionRecord).where(
                    AnalysisVersionRecord.analysis_id == query.analysis_id,
                    AnalysisVersionRecord.version <= version).order_by(AnalysisVersionRecord.version.desc()).limit(100))
                data = [{"version": item.version, "id": str(item.id), "created_at": item.created_at.isoformat()} for item in rows]
                answer = "Historial hasta la versión citada (últimas 100 versiones como máximo)."
            else:
                rows = self.session.scalars(select(ReviewRecord).where(ReviewRecord.analysis_id == query.analysis_id,
                    ReviewRecord.evaluation_version <= version, ReviewRecord.kind == "decision").order_by(ReviewRecord.revision.desc()).limit(100))
                data = [{"id": str(item.id), "state": item.state, "reason": item.reason,
                    "evaluation_version": item.evaluation_version, "actor": item.actor} for item in rows]
                answer = "Decisiones humanas registradas hasta esta versión (máximo 100); no son decisiones del asistente."
                sources.append(Source(kind="reviews", identifier=str(query.analysis_id), evaluation_version=version))
        else:
            insufficient = True
            answer = "La operación solicitada no está disponible. El asistente solo admite consultas de lectura."
        return ToolResult(topic=topic, answer=answer, data=data, sources=sources,
                          evaluation_version=version, insufficient_information=insufficient)


def converse(query: AssistantQuery, tools: ProcurementQueries):
    graph = StateGraph(AssistantState)
    graph.add_node("route_read_query", lambda state: {"topic": classify(query)})
    graph.add_node("authorized_query", lambda state: {"result": tools.execute(query, state["topic"])})
    graph.add_edge(START, "route_read_query")
    graph.add_edge("route_read_query", "authorized_query")
    graph.add_edge("authorized_query", END)
    with tracing_context(enabled=False):
        state = graph.compile().invoke({}, {"recursion_limit": 5})
    return {"status": "completed", "mode": "deterministic_read_only", "result": state["result"].model_dump(mode="json"),
        "usage": {"real_calls": 0, "input_tokens": None, "output_tokens": None, "cost_usd": None},
        "steps": ["route_read_query", "authorized_query"]}
