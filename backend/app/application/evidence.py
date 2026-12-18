import re
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from app.application.document_contracts import TextPage
from app.application.errors import ProcessingError
from app.application.llm_contracts import CandidateOffer
from app.domain.models import Offer, Reference, TextLocation

NUMERIC_CONTEXT = {
    "power": r"\b(?:potencia|power|kW|kVA)\b",
    "price": r"\b(?:precio|price|importe|total|valor|cost[oe]?|USD|EUR)\b",
    "delivery_days": r"\b(?:entrega|delivery|plazo|lead[ -]?time)\b",
    "warranty_months": r"\b(?:garant[ií]a|warranty|guarantee)\b",
}


def document_number(token: str) -> Decimal:
    # Convención explícita del corpus español: punto de miles y coma decimal.
    sign = token[0] if token.startswith(("+", "-")) else ""
    token = token.lstrip("+-")
    if "," in token:
        token = token.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", token):
        token = token.replace(".", "")
    return Decimal(sign + token)


def validate_candidate(payload: dict, document_id: str, offer_id: str, sha256: str,
                       pages: list[TextPage]) -> Offer:
    try:
        candidate = CandidateOffer.model_validate(payload)
    except ValidationError as exc:
        raise ProcessingError("invalid_llm_response", "La respuesta no cumple el esquema estructurado.") from exc
    page_map = {page.number: page for page in pages}
    fields = {}
    for name in type(candidate).model_fields:
        claim = getattr(candidate, name)
        if claim is None:
            fields[name] = None
            continue
        page = page_map.get(claim.page)
        if page is None or claim.quote not in page.text:
            raise ProcessingError("evidence_not_found", "La evidencia citada no existe en la página original.")
        value = claim.value
        if name in ("power", "price", "delivery_days", "warranty_months"):
            try:
                if not re.search(NUMERIC_CONTEXT[name], claim.quote, flags=re.IGNORECASE):
                    raise ValueError("Cita de otro concepto")
                if name == "delivery_days" and not re.search(r"\b(?:d[ií]as?|days?)\b", claim.quote, re.IGNORECASE):
                    raise ValueError("La unidad días debe ser explícita")
                if name == "warranty_months" and not re.search(r"\b(?:mes(?:es)?|months?)\b", claim.quote, re.IGNORECASE):
                    raise ValueError("La unidad meses debe ser explícita")
                parsed = Decimal(value)
                numbers = [document_number(token) for token in re.findall(r"(?<![\w.,\d+-])[+-]?\d+(?:[.,]\d+)*(?!\w|[.,]\d)", claim.quote)]
                if not parsed.is_finite() or parsed not in numbers:
                    raise ValueError("Valor sin evidencia")
                if name in ("delivery_days", "warranty_months"):
                    if not re.fullmatch(r"\d+", value):
                        raise ValueError("Entero requerido")
                    value = int(value)
            except (InvalidOperation, ValueError) as exc:
                raise ProcessingError("unsupported_value", "El valor numérico no está respaldado por la cita.") from exc
        elif not re.search(rf"(?<!\w){re.escape(value)}(?!\w)", claim.quote):
            raise ProcessingError("unsupported_value", "El valor declarado no aparece literalmente en la cita.")
        start = page.text.index(claim.quote)
        boxes = tuple(block.bbox for block in page.blocks
                      if block.bbox is not None and claim.quote in block.text)
        reference = Reference(
            document_id=document_id, page=page.number, quote=claim.quote,
            location=TextLocation(char_start=start, char_end=start + len(claim.quote), bounding_boxes=boxes),
        )
        fields[name] = {"value": value, "source": reference}
    try:
        return Offer(id=offer_id, document_id=document_id, document_sha256=sha256, **fields)
    except ValidationError as exc:
        raise ProcessingError("invalid_llm_response", "Los valores extraídos no cumplen el contrato del dominio.") from exc
