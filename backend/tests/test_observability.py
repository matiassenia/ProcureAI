import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry import metrics, trace

from app.infrastructure.config import Settings
from app.infrastructure.http_observability import SecurityObservabilityMiddleware, configure_telemetry
from app.infrastructure.observability import sanitize_metadata


def test_otlp_http_exports_only_safe_http_spans_and_metrics(monkeypatch):
    received = []

    class Collector(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append((self.path, self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Collector)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    providers = {}
    monkeypatch.setattr(trace, "set_tracer_provider", lambda value: providers.update(traces=value))
    monkeypatch.setattr(metrics, "set_meter_provider", lambda value: providers.update(metrics=value))
    try:
        configure_telemetry(Settings(otel_enabled=True, otel_endpoint=f"http://127.0.0.1:{server.server_port}"))
        monkeypatch.setattr(trace, "get_tracer", providers["traces"].get_tracer)
        monkeypatch.setattr(metrics, "get_meter", providers["metrics"].get_meter)
        app = FastAPI()
        app.add_middleware(SecurityObservabilityMiddleware)

        @app.get("/resource/{identifier}")
        def resource(identifier: str):
            return {"private": identifier}

        response = TestClient(app).get("/resource/confidential-document?password=secret-query", headers={"Authorization": "Bearer private-token"})
        assert response.status_code == 200
        providers["traces"].force_flush()
        providers["metrics"].force_flush()
        assert {path for path, _ in received} == {"/v1/traces", "/v1/metrics"}
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
        from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import ExportMetricsServiceRequest
        decoded = []
        for path, body in received:
            payload = ExportTraceServiceRequest() if path == "/v1/traces" else ExportMetricsServiceRequest()
            payload.ParseFromString(body)
            decoded.append(str(payload))
        exported = "\n".join(decoded)
        assert "http.server.requests" in exported and "http.server.duration" in exported
        assert "/resource/{identifier}" in exported
        for forbidden in ("confidential-document", "secret-query", "private-token", "Authorization"):
            assert forbidden not in exported
    finally:
        for provider in providers.values():
            provider.shutdown()
        server.shutdown()
        server.server_close()
        thread.join()


def test_metadata_redacts_sensitive_values_and_unknown_fields():
    safe = sanitize_metadata({"model": "sk-private", "error_code": "secret-password", "provider": "openai",
                              "input_tokens": 42, "prompt": "confidential", "estimated_cost_usd": "0.00010000"})
    assert safe["provider"] == "openai" and safe["input_tokens"] == 42
    assert safe["estimated_cost_usd"] == "0.00010000"
    assert "sk-private" not in json.dumps(safe) and "confidential" not in json.dumps(safe)
