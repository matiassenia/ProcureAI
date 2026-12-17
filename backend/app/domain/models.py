from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator


def reject_float(value):
    if isinstance(value, (float, bool)):
        raise ValueError("Use cadenas decimales o Decimal, nunca float ni booleanos")
    return value


PositiveDecimal = Annotated[
    Decimal, BeforeValidator(reject_float),
    Field(gt=0, allow_inf_nan=False, max_digits=24, decimal_places=8),
]
T = TypeVar("T")


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class TextLocation(Model):
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=1)
    bounding_boxes: tuple[tuple[float, float, float, float], ...] = ()


class Reference(Model):
    document_id: str = Field(min_length=1, max_length=120)
    page: int = Field(ge=1, strict=True)
    quote: Annotated[str, StringConstraints(strip_whitespace=False, min_length=1)]
    location: TextLocation | None = None
    origin: Literal["document", "manual_requirement"] = "document"


class Sourced(Model, Generic[T]):
    value: T
    source: Reference | None = None
    origin: Literal["extracted", "confirmed", "manual"] = "extracted"

    @model_validator(mode="after")
    def provenance_is_explicit(self):
        if (self.origin == "manual") != (self.source is None):
            raise ValueError("Un dato manual no tiene evidencia documental; los demás requieren fuente")
        return self


class PowerUnit(StrEnum):
    KW = "kW"
    KVA = "kVA"


class Rating(StrEnum):
    COP = "COP"
    PRP = "PRP"


class Currency(StrEnum):
    USD = "USD"
    EUR = "EUR"


class Offer(Model):
    id: str = Field(min_length=1, max_length=80)
    document_id: str = Field(min_length=1, max_length=120)
    document_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    power: Sourced[PositiveDecimal] | None = None
    unit: Sourced[PowerUnit] | None = None
    rating: Sourced[Rating] | None = None
    price: Sourced[PositiveDecimal] | None = None
    currency: Sourced[Currency] | None = None
    delivery_days: Sourced[Annotated[int, Field(ge=0, strict=True)]] | None = None
    warranty_months: Sourced[Annotated[int, Field(ge=1, strict=True)]] | None = None

    @model_validator(mode="after")
    def references_match_document(self):
        for name in type(self).model_fields:
            field = getattr(self, name)
            if isinstance(field, Sourced) and field.source and field.source.document_id != self.document_id:
                raise ValueError("La fuente del campo debe pertenecer al documento de la oferta")
        return self


class Requirement(Model):
    minimum_power: PositiveDecimal
    unit: PowerUnit
    rating: Rating
    source: Reference


class ExchangeRate(Model):
    currency: Currency
    usd_per_unit: PositiveDecimal
    source: Reference


class TechnicalStatus(StrEnum):
    ELIGIBLE = "eligible"
    CLARIFICATION = "clarification_required"
    INELIGIBLE = "ineligible"


class OfferResult(Model):
    offer_id: str
    technical_status: TechnicalStatus
    duplicate_of: str | None
    normalized_price_usd: Decimal | None
    comparable: bool
    missing_fields: tuple[str, ...]
    reasons: tuple[str, ...]


class Evaluation(Model):
    rules_version: Literal["1.0.0"] = "1.0.0"
    human_review_required: Literal[True] = True
    results: tuple[OfferResult, ...]
    ranking: tuple[str, ...]
    recommended_offer_id: str | None
