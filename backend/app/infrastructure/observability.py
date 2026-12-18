import logging
import re
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx

from app.infrastructure.config import Settings

logger = logging.getLogger(__name__)
ALLOWED_METADATA = {
    "provider", "model", "simulated", "real_calls", "attempt", "retry", "latency_ms",
    "input_tokens", "output_tokens", "estimated_cost_usd", "error_code",
    "prompt_version", "node", "event", "dataset_version", "field_accuracy", "evidence_precision",
    "requested_model", "resolved_model",
}


def sanitize_metadata(metadata):
    result = {}
    for key in ALLOWED_METADATA:
        value = metadata.get(key)
        if value is None or isinstance(value, (bool, int, float)):
            result[key] = value
        elif isinstance(value, str) and len(value) <= 100 and re.fullmatch(r"[A-Za-z0-9_.:/-]+", value) and not re.search(r"sk-|password|secret|token|Bearer", value, re.I):
            result[key] = value
    return result


class LangfuseMetadataObserver:
    """Exportación REST opt-in; no recibe prompts, archivos, nombres, citas ni respuestas."""

    def __init__(self, settings: Settings, client=None):
        self.settings = settings
        self.client = client

    def record(self, run_id: str, metadata: dict) -> None:
        settings = self.settings
        if not settings.langfuse_enabled:
            return
        if (not settings.langfuse_public_key or not settings.langfuse_secret_key
                or not settings.langfuse_public_key.get_secret_value().strip()
                or not settings.langfuse_secret_key.get_secret_value().strip()):
            logger.warning("Langfuse habilitado sin claves; exportación omitida")
            return
        sanitized = sanitize_metadata(metadata)
        timestamp = datetime.now(timezone.utc).isoformat()
        payload = {"batch": [
            {"id": str(uuid4()), "timestamp": timestamp, "type": "trace-create",
             "body": {"id": run_id, "name": "procureai.analysis", "metadata": {"content_exported": False}}},
            {"id": str(uuid4()), "timestamp": timestamp, "type": "event-create",
             "body": {"id": str(uuid4()), "traceId": run_id, "name": "llm.attempt", "metadata": sanitized}},
        ]}
        if sanitized.get("node") is not None:
            payload["batch"][1]["body"]["name"] = "workflow." + str(sanitized["node"])
        elif sanitized.get("attempt") is not None:
            event = payload["batch"][1]
            event["type"] = "generation-create"
            start = datetime.now(timezone.utc) - timedelta(milliseconds=sanitized.get("latency_ms") or 0)
            event["body"].update({"model": sanitized.get("model"), "startTime": start.isoformat(), "endTime": timestamp,
                "usageDetails": {key: sanitized[source] for key, source in (("input", "input_tokens"), ("output", "output_tokens"))
                                 if isinstance(sanitized.get(source), int)},
                "level": "ERROR" if sanitized.get("error_code") else "DEFAULT"})
        elif sanitized.get("dataset_version") is not None:
            payload["batch"][1]["body"]["name"] = "quality.evaluation"
            for name in ("field_accuracy", "evidence_precision"):
                if isinstance(sanitized.get(name), (int, float)):
                    payload["batch"].append({"id": str(uuid4()), "timestamp": timestamp, "type": "score-create",
                        "body": {"id": str(uuid4()), "traceId": run_id, "name": name,
                                 "value": sanitized[name], "dataType": "NUMERIC"}})
        try:
            auth = (settings.langfuse_public_key.get_secret_value(), settings.langfuse_secret_key.get_secret_value())
            url = settings.langfuse_base_url.rstrip("/") + "/api/public/ingestion"
            if self.client:
                response = self.client.post(url, json=payload, auth=auth, timeout=2)
            else:
                with httpx.Client(timeout=2) as client:
                    response = client.post(url, json=payload, auth=auth)
            response.raise_for_status()
        except httpx.HTTPError:
            # La observabilidad opcional nunca invalida un análisis ni revela el error remoto.
            logger.warning("Exportación de metadatos Langfuse no disponible")
