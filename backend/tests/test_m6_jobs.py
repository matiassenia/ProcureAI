from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest

from app.application.analyses import run_analysis
from app.application.jobs import LeaseLost, cancel, claim, enqueue, guard, renew_lease
from app.infrastructure.config import get_settings
from app.infrastructure.models import AnalysisRecord, AnalysisVersionRecord, JobRecord
from test_m3_integration import PDF_DIR, create, upload
from app.application.document_contracts import TextPage


def queued(client):
    http, session = client
    doc = upload(http, "A.pdf", (PDF_DIR / "A.pdf").read_bytes(), "application/pdf")
    run, _ = create(http, [{"document_id": doc["id"], "offer_id": "A"}])
    return http, session, UUID(run["id"])


@pytest.mark.integration
def test_async_enqueue_claim_checkpoint_and_single_publication(client, monkeypatch):
    http, session, run_id = queued(client)
    settings = get_settings()
    monkeypatch.setattr(settings, "async_processing", True)
    assert http.post(f"/api/v1/analyses/{run_id}/execute").json()["status"] == "queued"
    assert http.post(f"/api/v1/analyses/{run_id}/execute").json()["status"] == "queued"
    _, token = claim(session, settings)
    assert claim(session, settings) is None
    completed = run_analysis(session, run_id, settings, job_token=token)
    assert completed.status == "pending_human_review"
    job = session.get(JobRecord, run_id)
    assert job.status == "completed" and len(job.checkpoint["candidates"]) == 1 and job.attempts == 1
    assert len(job.checkpoint["pages"]) == 1
    assert len(completed.metrics) == 1 and completed.metrics[0]["outcome"] == "completed"
    assert session.get(AnalysisVersionRecord, (run_id, 1)) is not None
    assert claim(session, settings) is None
    assert http.post(f"/api/v1/analyses/{run_id}/execute").json()["status"] == "pending_human_review"
    assert session.query(AnalysisVersionRecord).filter_by(analysis_id=run_id).count() == 1


@pytest.mark.integration
def test_expired_worker_is_fenced_and_recovered(client):
    _, session, run_id = queued(client)
    settings = get_settings()
    enqueue(session, run_id)
    _, old_token = claim(session, settings)
    job = session.get(JobRecord, run_id)
    job.lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    session.commit()
    _, new_token = claim(session, settings)
    assert old_token != new_token
    with pytest.raises(LeaseLost):
        guard(session, run_id, old_token)
    assert run_analysis(session, run_id, settings, job_token=new_token).status == "pending_human_review"
    assert session.get(JobRecord, run_id).attempts == 2


@pytest.mark.integration
def test_cancel_revokes_token_and_never_publishes(client):
    http, session, run_id = queued(client)
    enqueue(session, run_id)
    _, token = claim(session, get_settings())
    assert cancel(session, run_id).status == "cancelled"
    with pytest.raises(LeaseLost):
        guard(session, run_id, token)
    assert http.get(f"/api/v1/analyses/{run_id}/report?format=pdf").status_code == 409
    assert claim(session, get_settings()) is None


@pytest.mark.integration
def test_recovery_attempts_are_bounded(client):
    _, session, run_id = queued(client)
    settings = get_settings()
    enqueue(session, run_id)
    for _ in range(settings.worker_max_attempts):
        assert claim(session, settings)
        job = session.get(JobRecord, run_id)
        job.lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
        session.commit()
    assert claim(session, settings) is None
    assert session.get(JobRecord, run_id).status == "failed"
    assert session.get(AnalysisRecord, run_id).result is None


@pytest.mark.integration
def test_retry_rbac_and_failure_history(client, monkeypatch):
    http, session, run_id = queued(client)
    settings = get_settings()
    enqueue(session, run_id)
    _, token = claim(session, settings)
    from app.application.errors import ProcessingError
    class Failed:
        name, model, simulated = "simulated", "test", True
        def extract(self, pages):
            raise ProcessingError("llm_provider_error", "Error controlado")
    run_analysis(session, run_id, settings, provider=Failed(), job_token=token)
    assert http.get(f"/api/v1/analyses/{run_id}/execution").json()["history"][-1]["error_code"] == "llm_provider_error"
    from app.infrastructure.models import UserRecord
    user = session.query(UserRecord).filter_by(username="regression-admin").one()
    user.role = "AUDITOR"
    session.commit()
    assert http.post(f"/api/v1/analyses/{run_id}/retry").status_code == 403
    assert http.post(f"/api/v1/analyses/{run_id}/cancel").status_code == 403
    assert http.get(f"/api/v1/analyses/{run_id}/execution").status_code == 200
    user.role = "PROCUREMENT"
    session.commit()
    assert http.post(f"/api/v1/analyses/{run_id}/retry").json()["status"] == "queued"
    _, token = claim(session, settings)
    assert run_analysis(session, run_id, settings, job_token=token).status == "pending_human_review"
    assert len(session.get(AnalysisRecord, run_id).metrics) == 2


@pytest.mark.integration
def test_incomplete_ocr_keeps_pages_and_blocks_recommendation(client, monkeypatch):
    http, session, run_id = queued(client)
    monkeypatch.setattr("app.application.analyses.isolated_extract", lambda *args: [TextPage(
        number=1, text="", origin="ocr", complete=False, quality_warnings=["ocr_failed"])])
    result = http.post(f"/api/v1/analyses/{run_id}/execute").json()
    assert result["status"] == "failed" and result["result"] is None
    assert result["error"]["code"] == "ocr_incomplete"
    quality = http.get(f"/api/v1/analyses/{run_id}/quality").json()["documents"][0]
    assert quality["text_status"] == "incomplete" and not quality["pages"][0]["complete"]
    assert http.get(f"/api/v1/documents/{quality['id']}/original").content == (PDF_DIR / "A.pdf").read_bytes()


@pytest.mark.integration
def test_ai_budget_counts_previous_worker_attempts(client, monkeypatch):
    _, session, run_id = queued(client)
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_max_calls_per_analysis", 1)
    monkeypatch.setattr(settings, "llm_max_retries", 0)
    record = session.get(AnalysisRecord, run_id)
    record.request = {**record.request, "provider": "openai"}
    session.commit()
    from app.application.errors import ProcessingError
    class RemoteFailure:
        name, model, simulated = "openai", "controlled-http", False
        calls = 0
        def extract(self, pages):
            self.calls += 1
            raise ProcessingError("llm_timeout", "Timeout controlado")
    provider = RemoteFailure()
    enqueue(session, run_id)
    _, token = claim(session, settings)
    run_analysis(session, run_id, settings, provider=provider, job_token=token)
    enqueue(session, run_id, retry=True)
    _, token = claim(session, settings)
    record = run_analysis(session, run_id, settings, provider=provider, job_token=token)
    assert provider.calls == 1 and len(record.metrics) == 1
    assert record.metrics[0]["real_calls"] == 1 and record.metrics[0]["estimated_cost_usd"] is None
    assert record.error["code"] == "ai_budget_exceeded"


@pytest.mark.integration
def test_logout_remains_available_after_rate_limit(client, monkeypatch):
    http, _ = client
    monkeypatch.setattr(get_settings(), "rate_limit_per_minute", 10)
    responses = [http.get("/api/v1/dashboard").status_code for _ in range(11)]
    assert 429 in responses
    assert http.post("/api/v1/auth/logout").status_code == 200
    assert http.get("/api/v1/dashboard").status_code == 401


@pytest.mark.integration
def test_heartbeat_cannot_resurrect_expired_lease(client):
    _, session, run_id = queued(client)
    enqueue(session, run_id)
    _, token = claim(session, get_settings())
    assert renew_lease(session, run_id, token, 120)
    job = session.get(JobRecord, run_id)
    job.lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    session.commit()
    assert not renew_lease(session, run_id, token, 120)
    with pytest.raises(LeaseLost):
        guard(session, run_id, token)
