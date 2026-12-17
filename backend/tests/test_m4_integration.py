from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.infrastructure.config import get_settings
from app.infrastructure.models import AnalysisRecord, AnalysisVersionRecord, ReviewRecord

pytestmark = pytest.mark.integration


@pytest.fixture
def workspace(client, monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "local_storage_path", tmp_path)
    monkeypatch.setattr(get_settings(), "storage_backend", "local")
    return client


def prepare(http, requisition_id=None):
    documents = []
    for name in ("A", "B", "C", "A2"):
        data = (Path(__file__).resolve().parents[1] / "fixtures" / "pdf" / f"{name}.pdf").read_bytes()
        response = http.post("/api/v1/documents/upload", files={"file": (f"{name}.pdf", data, "application/pdf")})
        assert response.status_code == 201
        documents.append({"document_id": response.json()["id"], "offer_id": name})
    response = http.post("/api/v1/analyses", json={"request_id": str(uuid4()), "provider": "simulated", "scenario": "generator_demo_v1", "documents": documents, "requisition_id": requisition_id})
    assert response.status_code == 201, response.text
    run = http.post(f"/api/v1/analyses/{response.json()['id']}/execute").json()
    assert run["status"] == "pending_human_review", run
    return run


def test_requisition_validation_pagination_dashboard_and_requirement_reuse(workspace):
    http, _ = workspace
    payload = {"title": "Generador industrial", "description": "Requisito registrado manualmente", "minimum_power": "1300", "unit": "kW", "rating": "COP", "comparison_currency": "USD"}
    for patch in ({"minimum_power": 1.2}, {"minimum_power": "NaN"}, {"comparison_currency": "EUR"}, {"title": ""}, {"unknown": True}):
        assert http.post("/api/v1/requisitions", json={**payload, **patch}).status_code == 422
    before = http.get("/api/v1/dashboard").json()
    response = http.post("/api/v1/requisitions", json=payload)
    assert response.status_code == 201
    requisition = response.json()
    assert requisition["technical_requirement"]["source"]["origin"] == "manual_requirement"
    assert http.get(f"/api/v1/requisitions/{requisition['id']}").json() == requisition
    assert http.get(f"/api/v1/requisitions/{uuid4()}").status_code == 404
    assert http.get("/api/v1/requisitions?limit=1&q=Generador").json()["items"][0]["id"] == requisition["id"]
    assert http.get("/api/v1/requisitions?offset=1&q=Generador").json()["items"] == []
    assert http.get("/api/v1/requisitions?limit=101").status_code == 422
    run = prepare(http, requisition["id"])
    assert run["result"]["requirement"]["minimum_power"] == "1300"
    assert run["result"]["exchange_rates"] == []
    assert run["result"]["evaluation"]["recommended_offer_id"] is None
    after = http.get("/api/v1/dashboard").json()
    assert after["requisitions"] == before["requisitions"] + 1
    assert after["documents"] == before["documents"] + 4
    assert http.get(f"/api/v1/analyses?requisition_id={requisition['id']}").json()["total"] == 1


def test_corrections_preserve_original_reevaluate_version_reports_and_manual_provenance(workspace):
    http, session = workspace
    run = prepare(http)
    identifier = run["id"]
    base = f"/api/v1/analyses/{identifier}"
    assert run["result"]["evaluation"]["ranking"] == ["A", "C"]
    original = http.get(f"{base}/versions/1").json()
    doc = run["result"]["offers"][0]["document_id"]
    original_bytes = http.get(f"/api/v1/documents/{doc}/original").content
    correction = {"expected_revision": 0, "offer_id": "A", "field": "price", "origin": "manual", "value": "200000", "reason": "Precio negociado manualmente"}
    response = http.post(f"{base}/corrections", json=correction)
    assert response.status_code == 200, response.text
    corrected = response.json()
    assert corrected["revision"] == 1
    assert corrected["result"]["evaluation"]["recommended_offer_id"] == "C"
    field = corrected["result"]["offers"][0]["price"]
    assert field == {"value": "200000", "origin": "manual", "source": None}
    assert http.get(f"/api/v1/documents/{doc}/original").content == original_bytes
    old = http.get(f"{base}/versions/1").json()
    assert old["result"] == original["result"] and not old["is_current"]
    report = http.get(f"{base}/report").json()
    assert report["evaluation_version"] == 2 and report["is_current"]
    text = http.get(f"{base}/report?download=true").text
    assert "aportado manualmente, sin evidencia documental" in text
    assert "HISTÓRICA / OBSOLETA" in http.get(f"{base}/report?download=true&version=1").text
    assert http.get(f"{base}/drafts").json()["evaluation_version"] == 2
    assert "Evaluación v2" in http.get(f"{base}/drafts?download=true").text
    assert http.get(f"{base}/report?version=999").status_code == 404
    assert http.get(f"{base}/report?version=0").status_code == 422
    assert http.post(f"{base}/corrections", json=correction).status_code == 409
    rows = http.get(f"{base}/reviews").json()["items"]
    assert len(rows) == 1
    assert rows[0]["changes"]["original"] == original["result"]["offers"][0]["price"]
    assert rows[0]["changes"]["corrected"]["origin"] == "manual"
    assert rows[0]["actor"] == "development_environment" and rows[0]["id"]
    assert http.get(f"{base}/comparison").json()["differences"]["A"] == "13000.00"
    assert len(session.scalars(select(AnalysisVersionRecord).where(AnalysisVersionRecord.analysis_id == identifier)).all()) == 2


def test_documentary_confirmation_validates_page_quote_value_and_rolls_back(workspace):
    http, _ = workspace
    run = prepare(http)
    base = f"/api/v1/analyses/{run['id']}"
    claim = run["result"]["offers"][0]["power"]
    payload = {"expected_revision": 0, "offer_id": "A", "field": "power", "origin": "confirmed", "value": claim["value"], "evidence": {"value": claim["value"], "page": claim["source"]["page"], "quote": claim["source"]["quote"]}, "reason": "Verificado contra original"}
    for patch in ({"quote": "texto inventado"}, {"page": 99}, {"value": "9999"}):
        response = http.post(f"{base}/corrections", json={**payload, "evidence": {**payload["evidence"], **patch}})
        assert response.status_code == 422, response.text
        assert http.get(base).json()["revision"] == 0
        assert http.get(f"{base}/versions").json()["total"] == 1
    confirmed = http.post(f"{base}/corrections", json=payload)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["result"]["offers"][0]["power"]["origin"] == "confirmed"
    # Una edición posterior conserva original y valor confirmado anterior.
    manual = {**payload, "expected_revision": 1, "origin": "manual", "value": "1100", "evidence": None}
    assert http.post(f"{base}/corrections", json=manual).status_code == 200
    review = http.get(f"{base}/reviews").json()["items"][0]
    assert review["changes"]["previous"]["origin"] == "confirmed"
    assert review["changes"]["original"]["origin"] == "extracted"
    assert http.get(base).json()["result"]["evaluation"]["recommended_offer_id"] == "C"


def test_decisions_require_reason_and_revision_and_invalidate_on_correction(workspace):
    http, _ = workspace
    run = prepare(http)
    base = f"/api/v1/analyses/{run['id']}"
    def decision(revision, state, reason="Justificación comercial registrada"):
        return http.post(f"{base}/decisions", json={"expected_revision": revision, "state": state, "reason": reason})
    assert decision(0, "recommendation_approved", "").status_code == 422
    assert decision(0, "recommendation_approved").status_code == 409
    assert decision(0, "reviewed").status_code == 200
    assert decision(0, "recommendation_rejected").status_code == 409
    approved = decision(1, "recommendation_approved")
    assert approved.status_code == 200 and approved.json()["review_state"] == "recommendation_approved"
    assert decision(2, "recommendation_rejected").json()["review_state"] == "recommendation_rejected"
    assert decision(3, "clarification_required").status_code == 200
    correction = {"expected_revision": 4, "offer_id": "C", "field": "warranty_months", "origin": "manual", "value": "12", "reason": "Aclaración manual recibida"}
    assert http.post(f"{base}/corrections", json=correction).json()["review_state"] == "pending_review"
    assert http.get(f"{base}/versions").json()["total"] == 2
    assert http.get(f"{base}/reviews?limit=2").json()["total"] == 5
    assert len(http.get(f"{base}/reviews?offset=2&limit=2").json()["items"]) == 2
    assert "C" not in [item["offer_id"] for item in http.get(f"{base}/drafts").json()["drafts"]]


@pytest.mark.parametrize("field,value", [("power", "-1"), ("price", "NaN"), ("currency", "ARS"), ("delivery_days", "1.2"), ("warranty_months", "0"), ("rating", "OTHER")])
def test_invalid_correction_is_atomic_and_recoverable(workspace, field, value):
    http, _ = workspace
    run = prepare(http)
    base = f"/api/v1/analyses/{run['id']}"
    payload = {"expected_revision": 0, "offer_id": "A", "field": field, "origin": "manual", "value": value, "reason": "Prueba de validación"}
    assert http.post(f"{base}/corrections", json=payload).status_code == 422
    assert http.get(base).json()["revision"] == 0
    assert http.get(f"{base}/reviews").json()["total"] == 0
    assert http.get(f"{base}/versions").json()["total"] == 1
    payload.update(field="delivery_days", value="10")
    assert http.post(f"{base}/corrections", json=payload).status_code == 200


def test_two_real_transactions_cannot_overwrite_same_revision(workspace):
    import os
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from sqlalchemy import create_engine, delete, func
    from sqlalchemy.orm import Session
    from app.application.errors import ProcessingError
    from app.application.review_contracts import DecisionInput
    from app.application.reviews import decide

    http, _ = workspace
    source = prepare(http)
    identifier = uuid4()
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    barrier = Barrier(2)
    try:
        # Solo este registro de prueba se confirma para hacerlo visible a dos conexiones reales.
        with Session(engine) as session:
            session.add(AnalysisRecord(id=identifier, status="pending_human_review", request={"provider": "simulated"},
                result=source["result"], report={}, events=[], metrics=[], drafts=[]))
            session.commit()

        def writer(state):
            with Session(engine) as session:
                barrier.wait(timeout=10)
                try:
                    decide(session, identifier, DecisionInput(expected_revision=0, state=state, reason="Decisión concurrente de prueba"))
                    return "saved"
                except ProcessingError as exc:
                    session.rollback()
                    return exc.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(writer, ["reviewed", "recommendation_rejected"]))
        assert sorted(results) == ["review_conflict", "saved"]
        with Session(engine) as session:
            assert session.get(AnalysisRecord, identifier).revision == 1
            assert session.scalar(select(func.count()).select_from(ReviewRecord).where(ReviewRecord.analysis_id == identifier)) == 1
    finally:
        with engine.begin() as connection:
            connection.execute(delete(ReviewRecord).where(ReviewRecord.analysis_id == identifier))
            connection.execute(delete(AnalysisRecord).where(AnalysisRecord.id == identifier))
        engine.dispose()
