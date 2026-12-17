from decimal import Decimal, ROUND_HALF_UP, localcontext

from app.domain.models import (
    Currency, Evaluation, ExchangeRate, Offer, OfferResult, Requirement, TechnicalStatus,
)

FIELD_LABELS = {
    "power": "potencia", "unit": "unidad", "rating": "régimen",
    "price": "precio", "currency": "moneda", "delivery_days": "plazo de entrega",
    "warranty_months": "garantía",
}


def detect_duplicates(offers: list[Offer]) -> dict[str, str]:
    canonical = {}
    duplicates = {}
    for offer in sorted(offers, key=lambda item: item.id):
        if offer.document_sha256 in canonical:
            duplicates[offer.id] = canonical[offer.document_sha256]
        else:
            canonical[offer.document_sha256] = offer.id
    return duplicates


def normalize_price(offer: Offer, rates: dict[Currency, Decimal]) -> Decimal | None:
    if offer.price is None or offer.currency is None or offer.currency.value not in rates:
        return None
    with localcontext() as context:
        context.prec = 50
        return (offer.price.value * rates[offer.currency.value]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def evaluate(
    offers: list[Offer], requirement: Requirement, exchange_rates: list[ExchangeRate]
) -> Evaluation:
    """Evalúa propuestas; no adjudica ni completa datos ausentes."""
    if len({offer.id for offer in offers}) != len(offers):
        raise ValueError("Los identificadores de oferta deben ser únicos")
    if len({rate.currency for rate in exchange_rates}) != len(exchange_rates):
        raise ValueError("Solo se admite una tasa explícita por moneda")
    if any(rate.currency == Currency.USD and rate.usd_per_unit != Decimal("1") for rate in exchange_rates):
        raise ValueError("La moneda base USD no puede tener una tasa distinta de 1")

    rates = {rate.currency: rate.usd_per_unit for rate in exchange_rates}
    rates[Currency.USD] = Decimal("1")
    duplicates = detect_duplicates(offers)
    results = []
    by_id = {offer.id: offer for offer in offers}

    for offer in sorted(offers, key=lambda item: item.id):
        duplicate_of = duplicates.get(offer.id)
        missing = tuple(
            name for name in (
                "power", "unit", "rating", "price", "currency", "delivery_days", "warranty_months"
            ) if getattr(offer, name) is None
        )
        reasons = [f"Dato no indicado: {FIELD_LABELS[field]}." for field in missing]

        if offer.power is None or offer.unit is None or offer.rating is None:
            status = TechnicalStatus.CLARIFICATION
            reasons.append("Se requiere aclarar potencia, unidad o régimen técnico ausente.")
        elif offer.unit.value != requirement.unit or offer.rating.value != requirement.rating:
            status = TechnicalStatus.CLARIFICATION
            reasons.append("Unidad o régimen distintos: no se asume equivalencia entre kW/kVA ni COP/PRP.")
        elif offer.power.value < requirement.minimum_power:
            status = TechnicalStatus.INELIGIBLE
            reasons.append("La potencia declarada es inferior al mínimo requerido.")
        else:
            status = TechnicalStatus.ELIGIBLE
            reasons.append("Cumple potencia mínima, unidad y régimen explícitos.")

        price = normalize_price(offer, rates)
        if offer.price is not None and offer.currency is not None:
            rate = rates.get(offer.currency.value)
            if rate is None:
                reasons.append("No hay tipo de cambio explícito; precio no comparable.")
        if duplicate_of is not None:
            reasons.append(f"Duplicado exacto de {duplicate_of}; excluido de la comparación.")
        comparable = status == TechnicalStatus.ELIGIBLE and duplicate_of is None and price is not None
        results.append(OfferResult(
            offer_id=offer.id, technical_status=status, duplicate_of=duplicate_of,
            normalized_price_usd=price, comparable=comparable, missing_fields=missing,
            reasons=tuple(reasons),
        ))

    ranking = tuple(result.offer_id for result in sorted(
        (result for result in results if result.comparable),
        key=lambda result: (
            result.normalized_price_usd,
            by_id[result.offer_id].delivery_days is None,
            by_id[result.offer_id].delivery_days.value if by_id[result.offer_id].delivery_days else 0,
            result.offer_id,
        ),
    ))
    return Evaluation(results=tuple(results), ranking=ranking, recommended_offer_id=ranking[0] if ranking else None)
