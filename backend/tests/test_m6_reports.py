from io import BytesIO

from openpyxl import load_workbook
import pymupdf
import pytest

from app.infrastructure.config import get_settings
from app.infrastructure.models import AnalysisRecord
from app.infrastructure.report_exports import excel_report
from test_m3_integration import PDF_DIR, upload, create


@pytest.fixture
def completed_analysis(client):
    http, session = client
    selections = []
    for name in ("A", "A2", "B", "C"):
        document = upload(http, name + ".pdf", (PDF_DIR / (name + ".pdf")).read_bytes(), "application/pdf")
        selections.append({"document_id": document["id"], "offer_id": name})
    analysis, _ = create(http, selections)
    completed = http.post(f"/api/v1/analyses/{analysis['id']}/execute")
    assert completed.status_code == 200
    assert completed.json()["status"] == "pending_human_review"
    return http, session, analysis["id"]


@pytest.mark.integration
def test_pdf_and_excel_open_persisted_case(completed_analysis):
    http, session, run_id = completed_analysis
    pdf = http.get(f"/api/v1/analyses/{run_id}/report?format=pdf")
    assert pdf.status_code == 200
    with pymupdf.open(stream=pdf.content, filetype="pdf") as document:
        text = "\n".join(page.get_text() for page in document)
        for expected in ("Resumen", "185000", "187000", "A2", "Evidencias", "Historial", "pending_review", "generator_demo_v1"):
            assert expected in text
    excel = http.get(f"/api/v1/analyses/{run_id}/report?format=xlsx")
    assert excel.status_code == 200
    workbook = load_workbook(BytesIO(excel.content))
    assert workbook.sheetnames == ["Resumen", "Comparación de ofertas", "Requisitos técnicos", "Evidencias", "Datos faltantes", "Historial de decisiones"]
    assert workbook["Comparación de ofertas"]["C2"].data_type == "n"
    assert workbook["Comparación de ofertas"]["E2"].value == 185000
    assert workbook["Comparación de ofertas"]["F2"].value == 21
    assert all(cell.data_type != "f" for sheet in workbook for row in sheet for cell in row)
    assert http.get(f"/api/v1/analyses/{run_id}/export.json").json()["comparison"]["evaluation"]["ranking"] == ["A", "C"]


@pytest.mark.integration
@pytest.mark.parametrize("payload", ["=HYPERLINK(\"https://untrusted\")", "+cmd", "-cmd", "@SUM(A1)", "\t=1+1", "\r=1+1"])
def test_excel_untrusted_text_never_formula(completed_analysis, payload):
    http, session, run_id = completed_analysis
    report = http.get(f"/api/v1/analyses/{run_id}/report").json()
    context = report["generation"]
    context["requisition"] = payload
    context["decisions"] = [{"created_at": "2026-12-17", "evaluation_version": 1, "revision": 1,
                             "actor": "test", "kind": "decision", "state": "reviewed", "reason": payload}]
    workbook = load_workbook(BytesIO(excel_report(report, context)))
    for cell in (workbook["Resumen"]["B2"], workbook["Historial de decisiones"]["G2"]):
        assert cell.value == payload.replace("\r", "\n") and cell.data_type == "s"


@pytest.mark.integration
def test_report_permissions_version_and_decisions(completed_analysis):
    http, session, run_id = completed_analysis
    http.post(f"/api/v1/analyses/{run_id}/decisions", json={"expected_revision": 0, "state": "reviewed", "reason": "Verificado por operador"}).raise_for_status()
    report = http.get(f"/api/v1/analyses/{run_id}/report").json()
    assert report["generation"]["decisions"][0]["reason"] == "Verificado por operador"
    http.post(f"/api/v1/analyses/{run_id}/corrections", json={"expected_revision": 1, "offer_id": "A", "field": "price", "origin": "manual", "value": "200000", "reason": "Precio actualizado"}).raise_for_status()
    pdf = http.get(f"/api/v1/analyses/{run_id}/report?format=pdf&version=1")
    assert "-v1.pdf" in pdf.headers["content-disposition"]
    with pymupdf.open(stream=pdf.content, filetype="pdf") as document:
        assert "OBSOLETA" in "".join(page.get_text() for page in document)
    assert http.get(f"/api/v1/analyses/{run_id}/report?format=xlsx&version=999").status_code == 404
    http.cookies.clear()
    for suffix in ("report?format=pdf", "report?format=xlsx", "export.json"):
        assert http.get(f"/api/v1/analyses/{run_id}/{suffix}").status_code == 401
