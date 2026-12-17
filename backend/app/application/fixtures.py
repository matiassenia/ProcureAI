"""Manifiesto manual explícito. No procesa PDF ni ejecuta un extractor LLM."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from app.domain.models import ExchangeRate, Offer, Reference, Requirement

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "fixtures"


@dataclass(frozen=True)
class FixtureDocument:
    id: str
    sha256: str
    content: str


@dataclass(frozen=True)
class FixtureScenario:
    documents: tuple[FixtureDocument, ...]
    offers: list[Offer]
    requirement: Requirement
    exchange_rates: list[ExchangeRate]


def load_fixtures() -> FixtureScenario:
    documents = tuple(
        FixtureDocument(name, sha256(data).hexdigest(), data.decode("utf-8"))
        for name in ("A.txt", "A2.txt", "B.txt", "C.txt", "scenario.txt")
        for data in [(FIXTURE_DIR / name).read_bytes()]
    )
    by_id = {doc.id: doc for doc in documents}

    def source(document_id: str, quote: str) -> Reference:
        if quote not in by_id[document_id].content:
            raise ValueError(f"Cita fixture ausente en {document_id}")
        return Reference(document_id=document_id, page=1, quote=quote)

    def field(document_id: str, value: str | int, quote: str):
        # Cada valor declarado debe ser visible literalmente en la cita del manifiesto.
        if str(value) not in quote:
            raise ValueError("Valor fixture sin evidencia textual")
        return {"value": value, "source": source(document_id, quote)}

    offers = []
    for offer_id, power, unit, rating, price, currency, days, warranty in (
        ("A", "1200", "kW", "COP", "185000", "USD", 21, 12),
        ("A2", "1200", "kW", "COP", "185000", "USD", 21, 12),
        ("B", "1500", "kVA", "PRP", "160000", "USD", 14, None),
        ("C", "1250", "kW", "COP", "170000", "EUR", 35, None),
    ):
        doc = by_id[f"{offer_id}.txt"]
        technical = f"Potencia: {power} {unit} {rating}"
        commercial = f"Precio: {currency} {price}"
        offers.append(Offer(
            id=offer_id, document_id=doc.id, document_sha256=doc.sha256,
            power=field(doc.id, power, technical), unit=field(doc.id, unit, technical),
            rating=field(doc.id, rating, technical), price=field(doc.id, price, commercial),
            currency=field(doc.id, currency, commercial),
            delivery_days=field(doc.id, days, f"Entrega: {days} días"),
            warranty_months=field(doc.id, warranty, f"Garantía: {warranty} meses") if warranty else None,
        ))

    return FixtureScenario(
        documents=documents, offers=offers,
        requirement=Requirement(
            minimum_power="1200", unit="kW", rating="COP",
            source=source("scenario.txt", "Requisito: al menos 1200 kW COP."),
        ),
        exchange_rates=[ExchangeRate(
            currency="EUR", usd_per_unit="1.10",
            source=source("scenario.txt", "Tipo de cambio ficticio: 1 EUR = 1.10 USD."),
        )],
    )
