from typing import Literal
from pydantic import Field, model_validator
from app.domain.models import Model, PositiveDecimal, PowerUnit, Rating
from app.application.llm_contracts import Claim

ReviewState = Literal["pending_review", "clarification_required", "reviewed", "recommendation_approved", "recommendation_rejected"]
ReviewField = Literal["power", "unit", "rating", "price", "currency", "delivery_days", "warranty_months"]


class RequisitionInput(Model):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=1, max_length=10000)
    minimum_power: PositiveDecimal
    unit: PowerUnit
    rating: Rating
    # El motor actual normaliza y ordena exclusivamente en USD.
    comparison_currency: Literal["USD"] = "USD"


class CorrectionInput(Model):
    expected_revision: int = Field(ge=0, strict=True)
    offer_id: str = Field(min_length=1, max_length=80)
    field: ReviewField
    origin: Literal["confirmed", "manual"]
    value: str | None = Field(max_length=100)
    evidence: Claim | None = None
    reason: str = Field(min_length=3, max_length=4000)

    @model_validator(mode="after")
    def explicit_evidence(self):
        if self.origin == "manual" and self.evidence is not None:
            raise ValueError("Un valor manual no puede llevar evidencia documental")
        if self.origin == "confirmed" and (self.evidence is None or self.evidence.value != self.value):
            raise ValueError("Confirme con evidencia del mismo valor")
        return self


class DecisionInput(Model):
    expected_revision: int = Field(ge=0, strict=True)
    state: ReviewState
    reason: str = Field(min_length=3, max_length=4000)
