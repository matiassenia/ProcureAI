"""Telemetría por lista permitida: nunca cuerpos, cabeceras, query o excepciones completas."""
import json
import logging
import time
from datetime import datetime, timezone
from uuid import UUID, uuid4

from opentelemetry import metrics, trace
from starlette.datastructures import MutableHeaders


class SafeJSONFormatter(logging.Formatter):
    def format(self, record):
        allowed = {key: getattr(record, key) for key in
                   ("correlation_id", "method", "route", "status", "latency_ms") if hasattr(record, key)}
        # Mensajes de bibliotecas pueden contener URLs, secretos o respuestas; no se exportan.
        event = record.msg if record.name.startswith("app.") and record.msg in (
            "http_request", "database_unavailable", "telemetry_unavailable") else "library_event"
        return json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(),
                           "level": record.levelname, "event": event, **allowed})


def configure_telemetry(settings):
    handler = logging.StreamHandler()
    handler.setFormatter(SafeJSONFormatter())
    logging.getLogger().handlers = [handler]
    logging.getLogger().setLevel(logging.INFO)
    for name in ("httpx", "httpx2", "httpcore", "httpcore2", "openai", "sqlalchemy.engine", "uvicorn.access"):
        logging.getLogger(name).setLevel(logging.WARNING)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    if settings.otel_enabled:
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
        resource = Resource({"service.name": "procureai"})
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otel_endpoint + "/v1/traces")))
        trace.set_tracer_provider(provider)
        metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=[PeriodicExportingMetricReader(
            OTLPMetricExporter(endpoint=settings.otel_endpoint + "/v1/metrics"))]))


class SecurityObservabilityMiddleware:
    def __init__(self, app):
        self.app = app
        meter = metrics.get_meter("procureai.http")
        self.requests = meter.create_counter("http.server.requests")
        self.errors = meter.create_counter("http.server.errors")
        self.latency = meter.create_histogram("http.server.duration", unit="s")

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        from app.infrastructure.config import get_settings
        headers = dict(scope["headers"])
        try:
            correlation = str(UUID(headers.get(b"x-correlation-id", b"").decode()))
        except (ValueError, UnicodeDecodeError):
            correlation = str(uuid4())
        scope.setdefault("state", {})["correlation_id"] = correlation
        started, status = time.perf_counter(), 500

        async def secured_send(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                result = MutableHeaders(scope=message)
                result["X-Correlation-ID"] = correlation
                result["X-Content-Type-Options"] = "nosniff"
                result["Referrer-Policy"] = "no-referrer"
                result["Cache-Control"] = "no-store"
                result["X-Frame-Options"] = "SAMEORIGIN"
                result["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'self'; sandbox"
                if get_settings().environment == "production":
                    result["Strict-Transport-Security"] = "max-age=31536000"
            await send(message)

        with trace.get_tracer("procureai.http").start_as_current_span("http.request", record_exception=False, set_status_on_exception=False) as span:
            try:
                await self.app(scope, receive, secured_send)
            finally:
                route = getattr(scope.get("route"), "path", "unmatched")
                elapsed = time.perf_counter() - started
                attrs = {"http.request.method": scope["method"], "http.route": route, "http.response.status_code": status}
                span.set_attributes({**attrs, "correlation_id": correlation})
                self.requests.add(1, attrs)
                self.latency.record(elapsed, attrs)
                if status >= 400:
                    self.errors.add(1, attrs)
                logging.getLogger(__name__).info("http_request", extra={"correlation_id": correlation,
                    "method": scope["method"], "route": route, "status": status, "latency_ms": round(elapsed * 1000, 3)})
