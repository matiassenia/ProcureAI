import logging
from datetime import datetime, timezone
from uuid import uuid4

import httpx

from app.infrastructure.config import Settings

logger = logging.getLogger(__name__)
ALLOWED_METADATA = {
    "provider", "model", "simulated", "real_calls", "attempt", "retry", "latency_ms",
    "input_tokens", "output_tokens", "estimated_cost_usd", "error_code",
}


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
        sanitized = {key: value for key, value in metadata.items() if key in ALLOWED_METADATA}
        timestamp = datetime.now(timezone.utc).isoformat()
        payload = {"batch": [
            {"id": str(uuid4()), "timestamp": timestamp, "type": "trace-create",
             "body": {"id": run_id, "name": "procureai.analysis", "metadata": {"content_exported": False}}},
            {"id": str(uuid4()), "timestamp": timestamp, "type": "event-create",
             "body": {"id": str(uuid4()), "traceId": run_id, "name": "llm.attempt", "metadata": sanitized}},
        ]}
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
