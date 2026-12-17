from datetime import datetime, timezone
from typing import Any, Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from app.application.errors import ProcessingError

NODE_NAMES = (
    "ingestion", "text_extraction", "structured_extraction", "schema_evidence_validation",
    "duplicate_detection", "currency_normalization", "technical_evaluation", "register_results",
    "generate_report", "generate_drafts", "pending_human_review",
)


class WorkflowState(TypedDict, total=False):
    error: dict | None
    completed_nodes: list[str]
    documents: Any
    pages: Any
    candidates: Any
    offers: Any
    duplicates: Any
    normalized_prices: Any
    evaluation: Any
    result: Any
    report: Any
    drafts: Any


def execute_workflow(handlers: dict[str, Callable], on_progress: Callable, on_failure: Callable) -> dict:
    """Grafo sin herramientas de agentes ni exportación automática de contenido."""
    graph = StateGraph(WorkflowState)

    def wrap(name):
        def node(state):
            on_progress(name, "started")
            try:
                update = handlers[name](state) or {}
                on_progress(name, "completed")
                return {**update, "completed_nodes": [*state.get("completed_nodes", []), name]}
            except ProcessingError as exc:
                error = {"code": exc.code, "message": exc.message, "node": name,
                         "at": datetime.now(timezone.utc).isoformat()}
            except Exception:
                error = {"code": "workflow_error", "message": "El análisis falló; no se publican resultados parciales.",
                         "node": name, "at": datetime.now(timezone.utc).isoformat()}
            return {"error": error}
        return node

    for index, name in enumerate(NODE_NAMES):
        graph.add_node(name, wrap(name))
        next_node = NODE_NAMES[index + 1] if index + 1 < len(NODE_NAMES) else END
        graph.add_conditional_edges(name, lambda state: "error" if state.get("error") else "next",
                                    {"error": "failed", "next": next_node})
    graph.add_node("failed", lambda state: (on_failure(state["error"]) or {}))
    graph.add_edge("failed", END)
    graph.add_edge(START, NODE_NAMES[0])
    # LANGSMITH_TRACING/LANGCHAIN_TRACING_V2 del host no deben exportar documentos.
    with tracing_context(enabled=False):
        return graph.compile().invoke({"error": None, "completed_nodes": []}, {"recursion_limit": 30})
