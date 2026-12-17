from dataclasses import dataclass
from typing import Any

from pydantic import ConfigDict, Field

from app.domain.models import Model


class Claim(Model):
    model_config = ConfigDict(str_strip_whitespace=False)
    value: str
    page: int = Field(strict=True, ge=1)
    quote: str = Field(min_length=1)


class CandidateOffer(Model):
    # Todos requeridos: un campo ausente del documento se expresa con null.
    power: Claim | None
    unit: Claim | None
    rating: Claim | None
    price: Claim | None
    currency: Claim | None
    delivery_days: Claim | None
    warranty_months: Claim | None


@dataclass(frozen=True)
class LLMResponse:
    payload: dict[str, Any]
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
