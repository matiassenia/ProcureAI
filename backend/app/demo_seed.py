"""Provisionamiento idempotente exclusivo del proyecto Docker de demostración."""
import json
import os
from pathlib import Path
import secrets

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.application.analysis_contracts import AnalysisRequest
from app.application.analyses import create_analysis
from app.application.delivery import CASE_ID, RUN_ID
from app.application.documents import ingest_document
from app.application.fixtures import FIXTURE_DIR, load_fixtures
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_engine
from app.infrastructure.models import AnalysisRecord, RequisitionRecord, UserRecord
from app.infrastructure.security import audit, create_user
from app.infrastructure.storage import make_storage


def main():
    settings = get_settings()
    if not settings.demo_delivery_enabled or get_engine().url.database != "procureai_demo":
        raise SystemExit("Provisionamiento permitido solo en la base procureai_demo con DEMO_DELIVERY_ENABLED=true")
    credentials = Path("/data/demo/credentials.json")
    with Session(get_engine()) as session:
        session.execute(text("SELECT pg_advisory_xact_lock(5485070)"))
        existing = session.get(RequisitionRecord, CASE_ID)
        if existing:
            if not credentials.exists() or not session.get(AnalysisRecord, RUN_ID):
                raise SystemExit("Demo incompleta: conservar volúmenes y revisar antes de continuar")
            print("Demo ya preparada; se conservan credenciales e historial.")
            return
        if session.scalar(select(UserRecord.id).limit(1)) or session.scalar(select(RequisitionRecord.id).limit(1)):
            raise SystemExit("La base no está vacía; no se modifica un entorno existente")
        accounts = []
        for role in ("ADMIN", "PROCUREMENT", "REVIEWER", "AUDITOR"):
            username = "demo." + role.lower()
            password = secrets.token_urlsafe(24)
            user = create_user(session, username, password, role)
            audit(session, "demo.provision", str(user.id), user_id=user.id)
            accounts.append({"username": username, "password": password, "role": role})
        scenario = load_fixtures()
        session.add(RequisitionRecord(id=CASE_ID, title="DEMO · Generador industrial de al menos 1.200 kW COP",
            description="Ejercicio ficticio para Orinoco Energy Solutions. Ofertas A, B, C y A2. "
                        "Tasa ficticia explícita: 1 EUR = 1,10 USD (scenario.txt). Sin adjudicación ni envío.",
            technical_requirement=scenario.requirement.model_dump(mode="json"), comparison_currency="USD"))
        session.flush()
        selections = []
        for label in ("A", "B", "C", "A2"):
            file = FIXTURE_DIR / "pdf" / f"{label}.pdf"
            doc = ingest_document(session, make_storage(settings), settings, file.name, file.read_bytes(), "application/pdf", commit=False)
            selections.append({"document_id": doc.id, "offer_id": label})
        # Guardar primero credenciales con permisos restrictivos; nunca imprimirlas en logs.
        credentials.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(credentials, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump({"notice": "DEMO FICTICIA · Solo uso local; no publicar", "users": accounts}, handle, indent=2)
        create_analysis(session, AnalysisRequest(request_id=RUN_ID, provider="simulated", scenario="generator_demo_v1",
                        requisition_id=CASE_ID, documents=selections))
    print("Demo preparada. Análisis pendiente de inicio desde el dashboard. Credenciales en volumen privado.")


if __name__ == "__main__":
    main()
