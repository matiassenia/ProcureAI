from uuid import uuid4

import pytest
from sqlalchemy import select
from app.infrastructure.models import EvaluationDocumentRecord

pytestmark = pytest.mark.integration


def test_persisted_demo_and_original_documents(client):
    http, session = client
    assert http.get("/health/ready").status_code == 200
    response = http.post("/api/v1/demo/evaluations", json={"mode": "fixtures"})
    assert response.status_code == 201, response.text
    snapshot = response.json()
    assert snapshot["mode"] == "fixtures"
    assert snapshot["evaluation"]["ranking"] == ["A", "C"]
    assert snapshot["evaluation"]["results"][-1]["normalized_price_usd"] == "187000.00"
    assert snapshot["ai_usage"] == {"provider": None, "calls": 0, "tokens": 0, "cost_usd": "0.00"}
    assert http.get(f"/api/v1/evaluations/{snapshot['id']}").json() == snapshot
    for offer in snapshot["offers"]:
        document = http.get(f"/api/v1/documents/{offer['document_id']}").json()
        assert document["sha256"] == offer["document_sha256"]
        for value in offer.values():
            if isinstance(value, dict) and "source" in value:
                assert value["source"]["quote"] in document["content"]
    link = session.execute(select(EvaluationDocumentRecord).where(
        EvaluationDocumentRecord.evaluation_id == snapshot["id"],
        EvaluationDocumentRecord.document_id == "A2.txt",
    )).scalar_one()
    assert link.duplicate_of == "A.txt"
    second = http.post("/api/v1/demo/evaluations", json={"mode": "fixtures"}).json()
    assert second["id"] != snapshot["id"]
    assert http.get(f"/api/v1/evaluations/{snapshot['id']}").json() == snapshot


def test_missing_resources_and_invalid_id(client):
    http, _ = client
    assert http.get(f"/api/v1/evaluations/{uuid4()}").status_code == 404
    assert http.get("/api/v1/evaluations/not-a-uuid").status_code == 422
    assert http.get("/api/v1/documents/absent.txt").status_code == 404
